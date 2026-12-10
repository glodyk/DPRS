# DPRS — Database (DuckDB)

Status: v0.4 (rancangan entitas pemeriksaan klaim, ADR-40…49, direvisi setelah review user 2026-12-10) · Engine: **DuckDB 2.0.1 (LTS)**, dipatok tepat di `backend/pyproject.toml` (`duckdb==2.0.1`) dan `backend/uv.lock`.
Keputusan dan alasan: ADR-04, ADR-05, ADR-27…29 di `ARCHITECTURE.md`; evaluasi lengkap di `DUCKDB_EVALUATION.md`.

## 1. File dan pengaturan
| Item | Nilai |
|---|---|
| File | `<DPRS_DATA_DIR>/dprs.duckdb` (default `data/dprs.duckdb`) |
| Kunci file | Dipegang backend selama berjalan. **Tidak ada proses lain** yang dapat membukanya, termasuk read-only (DuckDB CLI, DBeaver, script). Dilepas saat backend berhenti normal (setelah `CHECKPOINT`). |
| `memory_limit` | `DPRS_DB_MEMORY_LIMIT` (default `1GB`) |
| `threads` | `DPRS_DB_THREADS` (default `2`) |
| Ekstensi | `autoinstall_known_extensions=false`, `autoload_known_extensions=false`, `allow_community_extensions=false`: DuckDB tidak mengunduh apa pun |
| Akses | Baca: cursor per request (`Database.reader()`). Tulis: **hanya** lewat `DatabaseWriter` (satu thread, antrean, commit berkelompok) |
| Crash | Transaksi yang sudah di-commit selamat (WAL direplay saat dibuka); transaksi yang belum di-commit hilang. Diuji di `tests/integration/test_database.py` |

Tipe yang dipakai: `UUID` (document_id, job_id, …), `VARCHAR`, `INTEGER`/`BIGINT`, `DOUBLE`, `BOOLEAN`, `TIMESTAMPTZ`, `JSON`.
Catatan DuckDB: foreign key **tidak** mendukung `ON DELETE CASCADE` (DPRS tidak menghapus otomatis; penghapusan eksplisit berurutan), dan tipe kolom yang memiliki index/PK/UNIQUE tidak dapat di-ALTER (pakai pola rebuild, §3).

## 2. Tabel

### 2.1 Tabel yang sudah ada (M1, diterapkan)
| Tabel | Fungsi |
|---|---|
| `schema_migrations` | version, name, checksum (SHA-256 file SQL), duckdb_version, applied_at |
| `app_meta` | key/value fakta instalasi; `instance_id` (UUIDv7, dibuat sekali oleh migrasi 0001) |
| `settings` | key, value `JSON`, updated_at (dipakai Settings mulai M3/M9) |

Tabel M1 **tidak diubah** oleh rancangan di bawah. Semua tabel lain adalah **rencana** dan baru dibuat lewat migrasi pada milestone yang memakainya (ADR-28). Nama kolom bersifat rancangan dan difinalkan di Tahap 1 milestone terkait.

### 2.2 Istilah dan model entitas (ADR-40…46)
Istilah berikut dipakai sama di DATABASE, API, DOCUMENT_STANDARD, dan UI:

| Istilah (UI) | Tabel | Endpoint | Arti |
|---|---|---|---|
| Pengajuan klaim | `claim_submissions` | `/submissions` | Satu kiriman faskes untuk satu periode dan **satu** jenis klaim (RI atau RJ). Induk semua entitas lain |
| Berkas klaim | `claims` | `/claims` | Berkas **satu episode SEP di dalam satu pengajuan**. `claims` **bukan** pengajuan klaim; satu pengajuan berisi banyak berkas |
| Episode pelayanan | `episodes` | lewat `/claims` | Satu pelayanan ber-SEP, lintas pengajuan (berkas awal dan susulan untuk SEP yang sama menunjuk episode yang sama) |
| File PDF (dokumen) | `documents` | `/documents` | Satu **konten** PDF unik (SHA-256), lepas dari nama dan lokasinya |
| Lokasi file | `document_locations` | bagian dari `/documents/{id}` | Tempat konten itu ditemukan: sumber, path relatif, **nama file** |
| Halaman | `pages` | `/documents/{id}/pages` | Satu halaman dalam satu file |
| Segmen dokumen | `document_segments` | `/documents/{id}/segments` | Rentang halaman berurutan dalam satu file yang membentuk satu dokumen logis |
| Penugasan segmen | `segment_assignments` | lewat `/claims`, `/documents` | Status keterkaitan segmen dengan berkas klaim |

Lima unit dibedakan (ADR-43): **file PDF**, **halaman**, **segmen dokumen**, **episode pelayanan**, dan **berkas klaim**. Pengajuan (`claim_submissions`) adalah entitas induk.

```
facilities 1──* claim_submissions *──* claim_submissions          (submission_links: kind, decision_id)
                      │1
                      ├──* sources 1──* document_locations *──1 documents 1──* pages
                      │                 (file_name, hints)            │1
                      ├──* claims *──1 episodes ─* episode_links      └──* document_segments
                      │      │1                                              │1
                      │      └──────────* segment_assignments *──────────────┘
                      └──* recap_imports 1──* recap_rows (M4)   claims.recap_row_id → recap_rows

reviewer_profiles 1──* review_decisions 1──* decision_basis ──→ finding | assignment | segment | field (+ run_id)
review_decisions ──→ target (claim | finding | segment_assignment | episode | classification | field | checklist_item)
audit_events: ID entitas + aksi + decision_id/run_id (tanpa nilai identitas, tanpa nama file)
audit_key_versions: versi + sidik kunci HMAC (kunci sendiri di DPRS_DATA_DIR/keys/, bukan di DB)
```

Aturan relasi:
- Satu `documents` (SHA-256) dapat tercatat di beberapa pengajuan (pengiriman ulang) lewat `sources`/`document_locations` tanpa diekstrak ulang.
- **Nama file adalah atribut lokasi, bukan atribut konten.** Konten identik yang ditemukan dengan nama atau di folder berbeda tetap satu `document_id`; setiap nama dan lokasi tercatat sebagai baris `document_locations` sendiri dan tetap dapat ditelusuri (lihat §2.7).
- Setiap halaman termasuk tepat satu `document_segments` yang aktif; segmen tidak melintasi file.
- Satu segmen punya **paling banyak satu** penugasan aktif; satu berkas dapat menerima segmen dari beberapa file; satu file dapat memuat segmen dari beberapa berkas (ADR-40).
- `claims` unik per (`submission_id`, `episode_id`). Episode yang sama di pengajuan susulan adalah `claims` baru dengan riwayat lewat `episode_id`.
- `claims.service_type` diturunkan dari `claim_submissions.claim_type` (ADR-42); dugaan jenis lain disimpan sebagai temuan, bukan menimpa.

### 2.3 Fondasi yang wajib dibuat di M3
Fondasi M3 berarti **model data dan kontrak minimal** yang dibutuhkan agar M4–M9 dapat ditambahkan tanpa mengubah tabel inti. M3 tidak mengimplementasikan fungsi M4–M9 (impor rekap, ekstraksi, klasifikasi, validasi, konfirmasi berkas, laporan). Kolom yang baru dipakai milestone berikutnya boleh dibuat nullable di M3 atau ditambahkan lewat migrasi saat milestone itu, asalkan tidak mengubah arti kolom yang sudah ada.

| Tabel | Kolom rancangan | Catatan |
|---|---|---|
| `facilities` | `facility_id` UUID, `code`, `name`, `profile_id` (profil aturan, default `default`) | Menggantikan rencana `hospitals` |
| `claim_submissions` | `submission_id` UUID, `facility_id`, `period` (YYYY-MM), `claim_type` (`RI`/`RJ`, wajib), `kind` (`initial`, `supplement`, `correction`, `resubmission`), `status` (`draft`, `open`, `in_review`, `closed`), `created_at`, `closed_at`, `closed_by_profile_id`, `note` | `closed` adalah status akhir (§2.8) |
| `submission_links` | `from_submission_id` (pengajuan baru), `to_submission_id` (pengajuan yang dirujuk), `kind` (`supplements`, `corrects`, `resubmits`), `created_at`, `decision_id` | Append-only. Satu pengajuan boleh punya lebih dari satu induk. PK (`from`, `to`, `kind`). Menautkan ke pengajuan `closed` diperbolehkan karena tidak mengubah pengajuan itu |
| `sources` | `source_id` UUID, `submission_id`, path absolut lokal (tidak pernah keluar dari API), `label`, `registered_at` | |
| `documents` | `document_id` UUID PK, `sha256` UNIQUE, `size_bytes`, `page_count`, `read_status` (`pending`, `ok`, `partial`, `failed`), `read_error_code`, `is_small_file`, `revision`, `supersedes`, timestamps | **Hanya atribut konten.** Tidak ada `file_name`, path, `sep_number`, `hospital_id`, atau `service_type` (ADR-40, ADR-42) |
| `document_locations` | `location_id` UUID, `document_id`, `source_id`, `relative_path`, `file_name` (nama file sebagaimana ditemukan), `size_bytes`, `mtime`, `first_seen_at`, `last_seen_at`, `is_present`, `hints` JSON (dugaan dari nama file/folder lokasi ini, masing-masing dengan `origin`); UNIQUE(`source_id`, `relative_path`) | Satu-satunya tempat nama file disimpan. DOCUMENT_STANDARD §1.3 |
| `pages` (kerangka) | (`document_id`, `page_no`) PK; di M3 hanya baris per halaman dari `page_count` | Kolom ekstraksi diisi di M5 |
| `document_segments` | `segment_id` UUID, `document_id`, `page_from`, `page_to`, `doc_type` (null = belum diklasifikasi), `origin` (`m3_whole_file`, `classifier`, `manual`), `run_id` (bila mesin) atau `decision_id` (bila petugas), `is_current` | M3: satu segmen per file, `origin=m3_whole_file` (invarian 6) |
| `episodes` | `episode_id` UUID, `sep_number` (nullable), `sep_status` (`none`, `hint`, `confirmed`), `sep_origin` (`file_name`, `content`, `recap`, `manual`), `created_at` | Nomor SEP dari nama file atau OCR yang belum dikonfirmasi berstatus `hint`. Aturan deduplikasi §2.9 |
| `episode_links` | `from_episode_id`, `to_episode_id`, `kind` (`merged_into`, `merge_reverted`), `decision_id` (wajib), `created_at` | Append-only. Penggabungan episode hanya lewat keputusan petugas (§2.9) |
| `claims` | `claim_id` UUID, `submission_id`, `episode_id`, `recap_row_id` (nullable, diisi M4), `created_at`; UNIQUE(`submission_id`, `episode_id`) | Berkas klaim, bukan pengajuan. Status turunan §2.6 |
| `segment_assignments` | `assignment_id` UUID, `segment_id`, `claim_id` (null bila `unassigned`), `status` (`proposed`, `confirmed`, `unassigned`), `origin` (`file_name`, `content_identifier`, `inherited`, `manual`), `confidence` (0–1), `run_id` (usulan mesin) **atau** `decision_id` (tindakan petugas), `replaces_assignment_id`, `created_at` | Append-only, tanpa update. Penugasan aktif = baris terbaru per segmen yang belum digantikan (§2.10) |
| `reviewer_profiles` | `profile_id` UUID, `display_name`, `is_active`, `created_at` | Tidak dihapus bila pernah dipakai (ADR-46) |
| `review_decisions` | `decision_id` UUID, `target_type`, `target_id`, `action` (`confirm`, `override`, `mark_na`, `assign`, `split`, `merge`), `system_value` JSON, `decided_value` JSON, `basis_run_id`, `reason`, `profile_id`, `profile_name_at_decision`, `submission_id`, `decided_at`, `supersedes`, `bulk_action_id` | Append-only (ADR-44). Dasar keputusan §2.11 |
| `decision_basis` | `decision_id`, `basis_type` (`finding`, `assignment`, `segment`, `field`, `episode`), `basis_id`, `run_id` | Append-only. Daftar temuan/fakta versi tertentu yang dilihat petugas saat memutuskan |
| `audit_events` | `event_id` UUID, `at`, `actor_type` (`reviewer`, `system`), `actor_ref` (profil atau komponen@versi), `action`, `entity_type`, `entity_id`, `submission_id`, `status_before`, `status_after`, `field_key`, `value_hmac_before`, `value_hmac_after`, `hmac_key_version`, `decision_id`, `run_id`, `bulk_action_id` | Tanpa nilai identitas dan tanpa nama file (ADR-45, §2.12) |
| `audit_key_versions` | `key_version` INTEGER, `fingerprint` (HMAC-SHA256 kunci atas konstanta tetap; bukan kunci), `status` (`active`, `retired`, `lost`), `created_at`, `retired_at` | Kunci sendiri **tidak** di database (ARCHITECTURE §6.1) |

Yang **dipakai** fungsi M3 dari tabel di atas: pengajuan dan relasinya, sumber, registrasi dokumen dan lokasi, kerangka halaman, satu segmen per file, episode dan berkas dugaan, penugasan usulan dari nama file, profil petugas, keputusan `assign`/`confirm` atas penugasan segmen, `merge` atas episode, penutupan pengajuan (tindakan petugas yang diaudit), dan audit. Aksi lain (`override`, `mark_na`, `split`, konfirmasi berkas) baru dipakai di M6 dan M9.

### 2.4 Tabel milestone berikutnya
| Tabel | Milestone | Kolom rancangan |
|---|---|---|
| `recap_imports` | M4 | `import_id`, `submission_id`, `sha256`, `format` (txt/xlsx), `parser_version`, `row_count`, `imported_at`, `superseded_by` |
| `recap_rows` | M4 | `row_id`, `import_id`, `row_no`, kolom ternormalisasi (SEP, No. Kartu, No. RM, tanggal masuk/keluar, kode INA-CBG, tarif INA-CBG, tarif RS, Top Up bila ada), `raw` JSON. Kolom final setelah contoh rekap (Q-19) |
| `processing_runs` | M5 | `run_id`, `component`, `component_version`, `rule_set_ids`, `settings` JSON, `started_at`, `finished_at` |
| `pages` (lanjutan) | M5 | `method` (native/ocr/none), `reason`, `signals` JSON, `dpi`, `char_count`, `ocr_confidence`, `status`, `attempts`, `duration_ms`, `error_code`, `text_sha256`, `run_id`. Teks di `documents/<id>/pages/` |
| `jobs`, `job_items` | M5 | Sesuai ARCHITECTURE §4.1 |
| `activity_log` | M5 | Aktivitas untuk dashboard; hanya ID, tanpa nama file atau identitas |
| `doc_types` | M6 | `code`, `group` (`identity_admin`, `claim`, `medical`, `supporting`, `billing`, `other`), `label` |
| `rule_sets` | M6 | `rule_set_id`, `kind` (`classification`, `field_alias`, `checklist`, `identity`, `reconciliation`), `profile_id`, `version`, `content` JSON, `reference`, `active_from` (ADR-49) |
| `page_classifications` | M6 | `document_id`, `page_no`, `doc_type`, `confidence`, `evidence` JSON (aturan cocok, `inherited_from`), `rule_set_id`, `run_id`, `is_current` |
| `extracted_fields` | M7 | `field_id`, `document_id`, `page_no`, `segment_id`, `field_key`, `raw_value`, `normalized_value`, `value_status` (`ok`, `unreadable`, `candidate`), `method`, `confidence`, `extractor_version`, `run_id`. Semua kemunculan disimpan |
| `findings` | M8 | `finding_id`, `finding_key` (kunci stabil: aturan + lokasi bukti, untuk menampilkan riwayat lintas run), `claim_id`, `category` (`read`, `completeness`, `identity`, `reconciliation`, `extraction_quality`, `duplicate`, `assignment`), `rule_id`, `rule_version`, `severity`, `outcome`, `evidence` JSON (field_id, halaman, segmen), `run_id`, `is_current` |
| `identity_checks` | M8 | `claim_id`, `document_id`, `page_no`, `identifier_type`, `observed_field_id`, `reference_field_id` / `reference_recap_row_id`, `outcome` (`match`, `mismatch`, `not_present`, `unreadable`, `needs_review`), `rule_version`, `run_id` |
| `reconciliation_results` | M8 (dasar), M10 (billing) | `claim_id`, `rule_id`, `rule_version`, `source_kind`, `source_value`, `source_ref`, `compare_kind`, `compare_value`, `compare_ref`, `difference`, `tolerance`, `outcome`, `run_id` (ADR-48) |
| `admin_events` | M11 | `submission_id`, `event` (`bast`, `bakb_due`, `reject`, `return`), `event_date`, `due_date`, `note`, `decision_id` |

### 2.5 Aturan penulisan
- **Append-only** untuk `review_decisions`, `decision_basis`, `audit_events`, `segment_assignments`, `submission_links`, `episode_links`: repository hanya menyediakan insert. DuckDB tidak memiliki trigger, sehingga larangan update/delete ditegakkan di lapisan repository dan diuji (test memastikan tidak ada jalur update/delete).
- **Temuan dan fakta berversi:** perhitungan ulang menulis baris baru dengan `run_id` baru dan menandai yang lama `is_current=false`. Baris lama tidak dihapus.
- **Pengajuan `closed`:** lihat §2.8.
- Semua tulis tetap lewat `DatabaseWriter` (ADR-05).

### 2.6 Status turunan (ADR-44)
| Dimensi | Sumber | Nilai |
|---|---|---|
| Status baca | `documents.read_status` (dari `pages`) | `pending`, `ok`, `partial`, `failed` + kode alasan |
| Kelengkapan | `findings` completeness + keputusan | `not_assessed`, `complete`, `incomplete` |
| Identitas | `identity_checks` + keputusan | daftar lencana / `none` |
| Rekonsiliasi | `reconciliation_results` + keputusan | ringkasan per berkas: `not_assessed`, `match`, `mismatch`, `not_available`, `not_in_recap`, `missing_file` (nilai per hasil sama dengan DOCUMENT_STANDARD) |
| Status akhir berkas | **hanya** `review_decisions` | `unreviewed` ("Belum dikonfirmasi"), `result_confirmed` ("Hasil pemeriksaan dikonfirmasi"), `returned` |

Status akhir `result_confirmed` hanya berlaku bila `basis_run_id` keputusan konfirmasi terakhir sama dengan run validasi yang **berlaku saat ini** untuk berkas itu (§2.11). Bila ada run validasi baru, status akhir kembali `unreviewed` dan API menyertakan rujukan keputusan sebelumnya (`previous_decision_id`, `previous_basis_run_id`) sebagai riwayat, bukan sebagai konfirmasi.

Tidak ada nilai status yang bermakna disetujui, layak bayar, atau keputusan pembayaran (invarian 2).

Kolom `external_ref` untuk DESKON **belum** dibuat; ditambahkan lewat migrasi saat Fase 2 integrasi.

### 2.7 Nama file dan lokasi
- `documents` menyimpan identitas **konten** (SHA-256, ukuran, jumlah halaman). Nama file, path relatif, dan dugaan dari nama file/folder disimpan per baris `document_locations`.
- Konten identik dengan nama berbeda (mis. diganti nama oleh faskes, atau dikirim ulang di pengajuan lain) = satu `document_id` dengan beberapa lokasi. Semua lokasi tetap tercatat (`first_seen_at`, `last_seen_at`, `is_present`) dan tidak pernah dihapus, sehingga setiap nama yang pernah dipakai dapat ditelusuri per pengajuan dan per sumber.
- Dugaan (`hints`) melekat pada lokasi, karena dua nama file untuk konten yang sama dapat memberi dugaan SEP yang berbeda. Perbedaan dugaan antar-lokasi untuk satu dokumen menjadi temuan `assignment` (M8) atau tampil sebagai peringatan di UI M3, tidak dipilih diam-diam.
- Nama file tersedia untuk petugas di UI lokal; tidak pernah masuk log, `audit_events`, pesan error, atau nama file keluaran (ARCHITECTURE §6.2).

### 2.8 Pengajuan tertutup
- `closed` adalah status akhir dan tidak dapat dibuka kembali. Penutupan membutuhkan profil petugas aktif (`closed_by_profile_id`) dan dicatat di `audit_events` (`status_before`/`status_after`).
- Terhadap pengajuan `closed`, repository **menolak** (API: `409`, code `SUBMISSION_CLOSED`): perubahan atribut pengajuan; sumber, scan, dokumen, atau lokasi baru; berkas (`claims`) baru; segmen atau penugasan segmen baru; keputusan baru yang menargetkan pengajuan, berkas, segmen, atau temuan di dalamnya; run pemeriksaan baru (temuan, identitas, rekonsiliasi) atas berkasnya; dan impor rekap baru.
- Yang tetap boleh: membaca, membuat snapshot/backup, dan **menautkan** pengajuan baru ke pengajuan tertutup lewat `submission_links` (baris link milik pengajuan baru).
- Koreksi, susulan, atau pengiriman ulang selalu berupa **pengajuan baru** (`kind` `correction`/`supplement`/`resubmission`) yang menautkan ke pengajuan lama (ADR-41). Dokumen dengan SHA-256 yang sama dipakai ulang lewat lokasi baru di pengajuan baru, tanpa ekstraksi ulang.
- Seluruh riwayat pengajuan lama (dokumen, lokasi, segmen, penugasan, temuan, keputusan, audit) tetap utuh dan dapat dibaca.

### 2.9 Episode SEP dan deduplikasi
- Episode dibuat per kemungkinan SEP yang ditemukan. `sep_status`:
  - `none`: belum ada nomor SEP sama sekali;
  - `hint`: nomor berasal dari nama file, folder, atau OCR/ekstraksi yang belum dikonfirmasi;
  - `confirmed`: nomor dikonfirmasi oleh rekap (M4), oleh identifikasi isi yang memenuhi aturan konfirmasi (M7/M8, aturan berversi), atau oleh petugas.
- **Episode berstatus `none` atau `hint` tidak dideduplikasi otomatis**, termasuk bila nama file atau hasil OCR-nya sama. Setiap kemunculan tetap episode tersendiri sampai dikonfirmasi atau digabung petugas. Kemiripan hanya menghasilkan saran (temuan `duplicate` atau peringatan UI).
- Pemakaian ulang episode secara otomatis hanya untuk nomor SEP berstatus `confirmed` yang sama persis (mis. berkas susulan di pengajuan baru untuk SEP yang sudah dikonfirmasi).
- **Penggabungan episode** adalah tindakan eksplisit petugas: keputusan `merge` (target `episode`, `decision_basis` berisi episode yang digabung), baris `episode_links` (`merged_into`) yang menunjuk keputusan itu, penugasan segmen baru ke berkas episode tujuan (§2.10), dan audit event dengan `decision_id` yang sama. Episode dan berkas asal tidak dihapus. Pembatalan penggabungan = keputusan baru (`supersedes`) + baris `episode_links` `merge_reverted`.

### 2.10 Riwayat penugasan segmen vs riwayat keputusan
Dua riwayat ini berbeda dan saling merujuk:

| | `segment_assignments` | `review_decisions` |
|---|---|---|
| Mencatat | **Keadaan**: segmen ini ditugaskan ke berkas mana, dengan status apa, sejak kapan | **Tindakan petugas**: siapa memutuskan apa, atas dasar apa, dan alasannya |
| Ditulis oleh | Mesin (usulan, `run_id`) dan petugas (`decision_id`) | Hanya petugas |
| Perubahan | Baris baru dengan `replaces_assignment_id`; baris lama tidak diubah | Baris baru dengan `supersedes` |

Aturan:
- Setiap baris penugasan memiliki tepat satu dari `run_id` (usulan mesin, status `proposed`) atau `decision_id` (tindakan petugas).
- Setiap perubahan manual (konfirmasi usulan, pindah ke berkas lain, lepas menjadi `unassigned`, penugasan karena penggabungan episode) menulis **dalam satu transaksi**: satu `review_decisions` (aksi `assign` atau `confirm`, target = penugasan yang digantikan atau segmen), satu baris `segment_assignments` baru dengan `decision_id` itu dan `origin=manual` bila petugas mengubah tujuan, dan satu `audit_events` (`entity_type=segment_assignment`, `entity_id` = penugasan baru, `decision_id` sama).
- Penugasan aktif = baris terbaru per segmen yang tidak dirujuk `replaces_assignment_id` baris lain. Inilah arti "baris lama dinonaktifkan" pada ADR-43: baris lama menjadi tidak aktif karena digantikan, tanpa update pada baris itu. Usulan mesin dari run baru **tidak** menggantikan penugasan yang sudah dikonfirmasi petugas; perbedaannya menjadi temuan.

### 2.11 Dasar keputusan: run dan temuan
- Setiap keputusan atas hasil pemeriksaan menyimpan `basis_run_id` (run validasi M8 yang dilihat petugas) dan daftar temuan atau fakta yang menjadi dasarnya di `decision_basis` (ID temuan beserta `run_id`-nya).
- Keputusan **tidak berpindah** ke run berikutnya. Bila pemeriksaan ulang menghasilkan run baru, keputusan lama tetap tersimpan dan terlihat sebagai riwayat, tetapi tidak mengonfirmasi temuan run baru: status akhir berkas kembali `unreviewed` (§2.6), dan temuan baru tampil terbuka. `finding_key` hanya dipakai untuk menampilkan keputusan sebelumnya atas temuan yang setara sebagai rujukan.
- Konfirmasi massal (M9) menyimpan `basis_run_id` per berkas saat pratinjau; eksekusi menolak berkas yang run validasinya berubah setelah pratinjau (ADR-44).
- Keputusan M3 (penugasan segmen, penggabungan episode) merujuk penugasan atau episode yang dilihat petugas lewat `decision_basis`; `basis_run_id` diisi bila dasar keputusannya hasil run mesin.

### 2.12 Isi `audit_events`
- Hanya ID (UUID), kode aksi, kode status, kunci field, HMAC nilai, versi kunci, dan rujukan `decision_id`/`run_id`/`bulk_action_id`.
- Tidak pernah: No. SEP, No. RM, No. Kartu, NIK, nama, tanggal lahir, nama file, path, teks halaman, atau alasan bebas petugas (alasan disimpan di `review_decisions.reason`, dirujuk lewat `decision_id`).
- `hmac_key_version` wajib setiap kali kolom HMAC terisi, sehingga audit lama tetap diketahui versi kuncinya setelah rotasi atau kehilangan kunci (ARCHITECTURE §6.1).

## 3. Migrasi
- File: `backend/migrations/NNNN_nama.sql` (berurutan tanpa celah). Runner: `app/db/migrations.py`.
- Saat backend start: migrasi yang belum diterapkan dijalankan **satu transaksi per file** (DDL DuckDB transaksional), beserta hook Python bila ada (mis. `instance_id`), lalu dicatat di `schema_migrations`.
- **Backup otomatis**: bila DB sudah berisi skema dan ada migrasi baru, file DB ditutup lalu disalin ke `data/backups/dprs-<waktu>-before-<versi>.duckdb` **sebelum** migrasi dijalankan.
- Pengaman: checksum file migrasi yang sudah diterapkan harus sama (migrasi lama tidak boleh diedit); DB dengan versi skema lebih baru dari kode ditolak; migrasi gagal di-rollback seluruhnya.
- Mengubah tipe kolom ber-index: dalam satu migrasi `CREATE TABLE x_new …; INSERT INTO x_new SELECT …; DROP TABLE x; ALTER TABLE x_new RENAME TO x;` lalu buat ulang index.
- Test wajib untuk setiap migrasi baru: DB kosong → terbaru; DB versi sebelumnya (dengan data) → terbaru tanpa kehilangan data; idempoten.

## 4. Backup dan snapshot
| Kebutuhan | Cara | Kapan |
|---|---|---|
| Analisis di luar DPRS **saat DPRS berjalan** | Tombol **Buat snapshot** di UI, atau `POST /api/v1/system/snapshots` `{"format":"duckdb"}` / `{"format":"parquet"}` | Kapan saja; konsisten (satu transaksi, lewat writer) |
| Analisis saat DPRS **mati** | Buka `data/dprs.duckdb` langsung (sebaiknya read-only), atau `uv run python -m app.cli snapshot [--format parquet]` | Setelah backend berhenti normal |
| Backup manual | `uv run python -m app.cli backup` → `data/backups/dprs-<waktu>-manual.duckdb` | Backend mati |
| Backup sebelum migrasi | Otomatis | Saat start dengan migrasi baru |

Hasil snapshot: `data/snapshots/<id>/dprs-snapshot.duckdb` (buka dengan **DuckDB 2.0.x**) atau `data/snapshots/<id>/parquet/` (Parquet + `schema.sql` + `load.sql`, dapat dibaca DuckDB versi apa pun, pandas, Power BI), plus `manifest.json` (waktu, versi DuckDB, versi skema). Snapshot tidak pernah diubah oleh DPRS. Kunci HMAC audit (`data/keys/`, mulai M3) **tidak** ikut snapshot maupun backup database; backup kunci dilakukan terpisah sesuai ARCHITECTURE §6.1 (ADR-45). Hapus snapshot lama secara manual bila tidak diperlukan; snapshot berisi data pasien.

Contoh membuka snapshot dari DuckDB yang sama dengan DPRS (tanpa instalasi tambahan):
```powershell
cd backend
uv run python -c "import duckdb; c=duckdb.connect('../data/snapshots/<id>/dprs-snapshot.duckdb', read_only=True); print(c.sql('SELECT * FROM app_meta'))"
```

## 5. Versi DuckDB dan kompatibilitas
- DPRS memakai DuckDB dari `backend/.venv` sendiri (`uv sync` memasang versi yang persis tercatat di `uv.lock`). DuckDB lain di laptop tidak dipakai dan tidak diubah.
- Versi yang dipakai terlihat di health check (`components.database.version`) dan di `schema_migrations.duckdb_version`.
- **File DuckDB 2.0.x mungkin tidak dapat dibuka oleh DuckDB 1.x.** Untuk tool eksternal versi lain, gunakan snapshot **Parquet**.

### Prosedur upgrade DuckDB (hanya bila diputuskan)
1. Hentikan DPRS; `uv run python -m app.cli backup` (dan simpan snapshot Parquet sebagai cadangan lintas versi).
2. Ubah pin di `pyproject.toml`, `uv lock`, jalankan seluruh test.
3. Start DPRS; periksa health dan data.
4. Bila gagal: kembalikan pin lama (`git checkout` pada `pyproject.toml`/`uv.lock`, `uv sync`), salin file backup ke `data/dprs.duckdb`.

### Bila database tidak dapat dibuka
| Pesan | Penyebab | Tindakan |
|---|---|---|
| `Database sedang dipakai proses lain` | DPRS lain, DuckDB CLI, atau DBeaver membuka file | Tutup proses tersebut; di Windows cek Task Manager (python.exe) atau jalankan `scripts\stop.ps1` |
| `Database tidak dapat dibuka … versi DuckDB lain` | File dibuat/diubah DuckDB versi lain | Jangan buka file DPRS dengan DuckDB versi lain dalam mode tulis. Pulihkan dari `data/backups/` |
| `schema version … newer than this DPRS` | Kode DPRS lebih lama dari database | Gunakan versi DPRS yang sesuai, atau pulihkan backup |
| `checksum mismatch` | File migrasi lama diedit | Kembalikan file migrasi ke versi aslinya |

Memulihkan backup: hentikan DPRS → ganti nama `data/dprs.duckdb` (simpan sebagai cadangan) → salin file dari `data/backups/` menjadi `data/dprs.duckdb` → start DPRS.

## 6. Riwayat perubahan
| Tanggal | Versi | Perubahan |
|---|---|---|
| 2026-12-09 | v0.2 | DuckDB menggantikan SQLite; migrasi, backup, snapshot |
| 2026-12-10 | v0.3 | Entitas pemeriksaan klaim (ADR-40…49): pengajuan, lima unit, keputusan, audit |
| 2026-12-10 | v0.4 | Revisi setelah review PR #3: `file_name` dan dugaan pindah ke `document_locations` (§2.7); istilah pengajuan vs berkas klaim (§2.2); pengajuan `closed` (§2.8); episode tanpa SEP tidak dideduplikasi otomatis, `episode_links` (§2.9); `segment_assignments` tanpa update (`replaces_assignment_id`) dan relasinya dengan keputusan dan audit (§2.10); `basis_run_id` + `decision_basis` (§2.11); `audit_key_versions`; batas fondasi M3 (§2.3) |
