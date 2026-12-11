# DPRS — Database (DuckDB)

Status: v0.6.1 (entitas pemeriksaan klaim, ADR-40…50; tabel M3 **diterapkan** oleh migrasi 0002 di slice M3.2, 2026-12-11) · Engine: **DuckDB 2.0.1 (LTS)**, dipatok tepat di `backend/pyproject.toml` (`duckdb==2.0.1`) dan `backend/uv.lock`.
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
| `settings` | key, value `JSON`, updated_at (dipakai mulai M3: kunci `reviewer.current_profile_id` untuk profil terpilih; Settings lain M9) |

Tabel M1 **tidak diubah** oleh rancangan di bawah (struktur tetap; M3 hanya menambah baris `settings`; dibuktikan oleh `tests/integration/test_migration_0002.py`). Semua tabel lain adalah **rencana** dan baru dibuat lewat migrasi pada milestone yang memakainya (ADR-28). Nama kolom bersifat rancangan dan difinalkan di Tahap 1 milestone terkait.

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
| Penugasan segmen | `segment_assignments` | lewat `/claims`, `/documents` | Status keterkaitan segmen dengan berkas klaim **di satu pengajuan** (ADR-50) |
| Run mesin | `processing_runs` | lewat `/scans` (M3) | Satu eksekusi komponen mesin dengan versi dan pengaturannya; di M3 satu run per scan |
| Scan | `source_scans` | `/scans` | Satu penelusuran satu sumber: status, hitungan, pembatalan |

Lima unit dibedakan (ADR-43): **file PDF**, **halaman**, **segmen dokumen**, **episode pelayanan**, dan **berkas klaim**. Pengajuan (`claim_submissions`) adalah entitas induk.

```
facilities 1──* claim_submissions *──* claim_submissions          (submission_links: kind, decision_id)
                      │1
                      ├──* sources 1──* source_scans *──1 processing_runs
                      │       │1
                      │       └──* document_locations *──1 documents 1──* pages
                      │            (file_name, hints,               │1
                      │             replaces_location_id)           └──* document_segments
                      ├──* claims *──1 episodes ─* episode_links           │1
                      │      │1                                             │
                      │      └───────* segment_assignments *───────────────┘
                      ├──────────────* segment_assignments   (submission_id wajib, ADR-50)
                      └──* recap_imports 1──* recap_rows (M4)   claims.recap_row_id → recap_rows

reviewer_profiles 1──* review_decisions 1──* decision_basis ──→ finding | assignment | segment | field (+ run_id)
review_decisions ──→ target (claim | finding | segment_assignment | episode | classification | field | checklist_item)
audit_events: ID entitas + aksi + decision_id/run_id (tanpa nilai identitas, tanpa nama file)
audit_key_versions: versi + sidik kunci HMAC (kunci sendiri di DPRS_DATA_DIR/keys/, bukan di DB)
```

Aturan relasi:
- Satu `documents` (SHA-256) dapat tercatat di beberapa pengajuan (pengiriman ulang) lewat `sources`/`document_locations` tanpa diekstrak ulang.
- **Nama file adalah atribut lokasi, bukan atribut konten.** Konten identik yang ditemukan dengan nama atau di folder berbeda tetap satu `document_id`; setiap nama dan lokasi tercatat sebagai baris `document_locations` sendiri dan tetap dapat ditelusuri (lihat §2.7).
- Setiap halaman termasuk tepat satu `document_segments` yang aktif; segmen tidak melintasi file. Segmen melekat pada dokumen, sehingga dokumen yang terdaftar di beberapa pengajuan memakai segmen yang sama.
- Satu segmen punya **paling banyak satu** penugasan aktif **per pengajuan** (ADR-50, §2.10); satu berkas dapat menerima segmen dari beberapa file; satu file dapat memuat segmen dari beberapa berkas (ADR-40).
- `segment_assignments.claim_id` selalu berkas di pengajuan yang sama dengan `segment_assignments.submission_id`.
- `claims` unik per (`submission_id`, `episode_id`). Episode yang sama di pengajuan susulan adalah `claims` baru dengan riwayat lewat `episode_id`.
- `claims.service_type` diturunkan dari `claim_submissions.claim_type` (ADR-42); dugaan jenis lain disimpan sebagai temuan, bukan menimpa.

### 2.3 Fondasi yang wajib dibuat di M3
**Diterapkan (M3.2, 2026-12-11)** oleh `backend/migrations/0002_claim_submission_foundation.sql`: 19 tabel di bawah, dengan PK, FK, UNIQUE, CHECK, dan index sesuai `M3_SPECIFICATION.md` §6.1. Nama kolom yang difinalkan saat implementasi:
- `audit_events.occurred_at` menggantikan rancangan `at`, karena `at` adalah kata tercadang di DuckDB 2.0.1 (error parser).
- `document_locations.mtime_ns` (BIGINT, nanodetik dari `os.stat`) menggantikan `mtime`, agar perbandingan waktu ubah persis tanpa pembulatan.
- `sources.root_path` untuk path absolut lokal.
- Tambahan stempel waktu `facilities.created_at`, `document_segments.created_at`.
- CHECK tambahan: `document_segments` tepat satu dari `run_id`/`decision_id`; `episodes` `sep_status='none'` ⇔ `sep_number` null; `audit_events.action` harus berupa kode `xxx.yyy`; `documents.sha256` 64 hex huruf kecil; `audit_key_versions.fingerprint` 64 hex.
- FK komposit (`claim_id`, `submission_id`) → `claims` **dideklarasikan**, setelah spike membuktikan perilakunya (§2.15).
- FK komposit `source_scans` (`source_id`, `submission_id`) → `sources` (`source_id`, `submission_id`), dengan UNIQUE(`source_id`, `submission_id`) di `sources` sebagai kunci rujukan: scan selalu tercatat untuk pengajuan pemilik sumbernya (spike 5, review PR #5). Kedua kolom tidak pernah di-update.
- `document_locations.replaces_location_id` dan `segment_assignments.replaces_assignment_id` **tanpa FK** ke tabelnya sendiri, hanya UNIQUE. FK self-reference diterima DuckDB 2.0.1 untuk insert, tetapi membuat kedua format snapshot (`COPY FROM DATABASE`, `EXPORT DATABASE`) gagal (spike 4). Validitas rujukan ditegakkan repository (§2.7, §2.10) dan dapat diperiksa dengan `broken_references()` di `locations.py`/`assignments.py`.

Fondasi M3 berarti **model data dan kontrak minimal** yang dibutuhkan agar M4–M9 dapat ditambahkan tanpa mengubah tabel inti. M3 tidak mengimplementasikan fungsi M4–M9 (impor rekap, ekstraksi, klasifikasi, validasi, konfirmasi berkas, laporan). Kolom yang baru dipakai milestone berikutnya boleh dibuat nullable di M3 atau ditambahkan lewat migrasi saat milestone itu, asalkan tidak mengubah arti kolom yang sudah ada.

| Tabel | Kolom rancangan | Catatan |
|---|---|---|
| `facilities` | `facility_id` UUID, `code`, `name`, `profile_id` (profil aturan, default `default`) | Menggantikan rencana `hospitals` |
| `claim_submissions` | `submission_id` UUID, `facility_id`, `period` (YYYY-MM), `claim_type` (`RI`/`RJ`, wajib), `kind` (`initial`, `supplement`, `correction`, `resubmission`), `status` (`draft`, `open`, `in_review`, `closed`), `created_at`, `closed_at`, `closed_by_profile_id`, `note` | Siklus status §2.14: dibuat `open`, otomatis `in_review` pada keputusan pertama, `closed` terminal (§2.8). `draft` disimpan di enum, tidak dipakai di M3. Nama faskes tidak diubah di M3 |
| `submission_links` | `from_submission_id` (pengajuan baru), `to_submission_id` (pengajuan yang dirujuk), `kind` (`supplements`, `corrects`, `resubmits`), `created_at`, `decision_id` | Append-only. Satu pengajuan boleh punya lebih dari satu induk. PK (`from`, `to`, `kind`). Menautkan ke pengajuan `closed` diperbolehkan karena tidak mengubah pengajuan itu |
| `sources` | `source_id` UUID, `submission_id`, path absolut lokal (tidak pernah keluar dari API), `label`, `registered_at` | |
| `documents` | `document_id` UUID PK, `sha256` UNIQUE, `size_bytes`, `page_count` (null bila belum terbaca), `read_status` (`pending`, `ok`, `partial`, `failed`), `read_error_code`, `is_small_file`, `revision`, timestamps | **Hanya atribut konten.** Tidak ada `file_name`, path, `sep_number`, `hospital_id`, atau `service_type` (ADR-40, ADR-42). Di M3 `read_status` selalu `pending`; kegagalan membaca jumlah halaman dicatat di `read_error_code` (`not_pdf`, `pdf_encrypted`, `pdf_corrupt`, `pdf_timeout`, `pdf_not_inspected`; ARCHITECTURE §4.2). Rencana kolom `supersedes` diganti relasi lokasi `replaces_location_id` (§2.7) |
| `document_locations` | `location_id` UUID, `document_id`, `source_id`, `relative_path`, `file_name` (nama file sebagaimana ditemukan), `size_bytes`, `mtime_ns`, `first_seen_at`, `last_seen_at`, `is_present`, `hints` JSON (dugaan dari nama file/folder lokasi ini, masing-masing dengan `origin`), `replaces_location_id` (lokasi sebelumnya di path yang sama, null untuk yang pertama), `run_id` (wajib, FK → `processing_runs`: run scan yang membuat baris; tidak berubah); index(`source_id`, `relative_path`), index(`document_id`), UNIQUE(`replaces_location_id`) tanpa FK self-reference (§2.15 spike 4) | Satu-satunya tempat nama file disimpan. Satu baris = satu **konten** pada satu path; isi yang berubah di path sama = baris baru (§2.7). Satu rantai dan satu lokasi terkini per path dijamin writer, bukan oleh UNIQUE saja (§2.7). `document_id`, `source_id`, `relative_path`, `file_name` tidak pernah diubah. DOCUMENT_STANDARD §1.3 |
| `pages` (kerangka) | (`document_id`, `page_no`) PK; di M3 hanya baris per halaman dari `page_count` | Kolom ekstraksi diisi di M5 |
| `document_segments` | `segment_id` UUID, `document_id`, `page_from`, `page_to`, `doc_type` (null = belum diklasifikasi), `origin` (`m3_whole_file`, `classifier`, `manual`), `run_id` (bila mesin) atau `decision_id` (bila petugas), `is_current` | M3: satu segmen per file, `origin=m3_whole_file` (invarian 6) |
| `episodes` | `episode_id` UUID, `sep_number` (nullable), `sep_status` (`none`, `hint`, `confirmed`), `sep_origin` (`file_name`, `folder_name`, `content`, `recap`, `manual`), `created_at` | Nomor SEP dari nama file atau OCR yang belum dikonfirmasi berstatus `hint`. Aturan deduplikasi §2.9 |
| `episode_links` | `from_episode_id`, `to_episode_id`, `kind` (`merged_into`, `merge_reverted`), `decision_id` (wajib), `created_at` | Append-only. Penggabungan episode hanya lewat keputusan petugas (§2.9) |
| `claims` | `claim_id` UUID, `submission_id`, `episode_id`, `recap_row_id` (nullable, diisi M4), `created_at`; UNIQUE(`submission_id`, `episode_id`) | Berkas klaim, bukan pengajuan. Status turunan §2.6 |
| `segment_assignments` | `assignment_id` UUID, `segment_id`, `submission_id` (**wajib**, termasuk untuk `unassigned`; ADR-50), `claim_id` (null bila `unassigned`; bila terisi, berkas di `submission_id` yang sama), `status` (`proposed`, `confirmed`, `unassigned`), `origin` (`file_name`, `content_identifier`, `inherited`, `manual`; `null` untuk `unassigned` dari mesin tanpa dugaan), `confidence` (0–1), `run_id` (usulan mesin) **atau** `decision_id` (tindakan petugas), `replaces_assignment_id`, `created_at`; index(`segment_id`, `submission_id`), UNIQUE(`replaces_assignment_id`) tanpa FK self-reference (§2.15 spike 4) | Append-only, tanpa update. Penugasan aktif = baris per (`segment_id`, `submission_id`) yang belum digantikan; satu penugasan aktif per pasangan dijamin writer, bukan oleh UNIQUE saja (§2.10) |
| `reviewer_profiles` | `profile_id` UUID, `display_name`, `is_active`, `created_at` | Tidak dihapus bila pernah dipakai (ADR-46). `display_name` boleh diubah (diaudit: kunci field tanpa nilai; keputusan tetap menyimpan nama saat itu). Profil terpilih disimpan server-side di `settings` (`reviewer.current_profile_id`); menonaktifkan profil terpilih mengosongkan pilihan |
| `review_decisions` | `decision_id` UUID, `target_type`, `target_id`, `action` (`confirm`, `override`, `mark_na`, `assign`, `split`, `merge`), `system_value` JSON, `decided_value` JSON, `basis_run_id`, `reason`, `profile_id`, `profile_name_at_decision`, `submission_id`, `decided_at`, `supersedes`, `bulk_action_id` | Append-only (ADR-44). Dasar keputusan §2.11 |
| `decision_basis` | `decision_id`, `basis_type` (`finding`, `assignment`, `segment`, `field`, `episode`), `basis_id`, `run_id` | Append-only. Daftar temuan/fakta versi tertentu yang dilihat petugas saat memutuskan |
| `audit_events` | `event_id` UUID, `occurred_at`, `actor_type` (`reviewer`, `system`), `actor_ref` (profil atau komponen@versi), `action`, `entity_type`, `entity_id`, `submission_id`, `status_before`, `status_after`, `field_key`, `value_hmac_before`, `value_hmac_after`, `hmac_key_version`, `decision_id`, `run_id`, `bulk_action_id` | Tanpa nilai identitas dan tanpa nama file (ADR-45, §2.12) |
| `audit_key_versions` | `key_version` INTEGER, `fingerprint` (HMAC-SHA256 kunci atas konstanta tetap; bukan kunci), `status` (`active`, `retired`, `lost`), `created_at`, `retired_at` | Kunci sendiri **tidak** di database (ARCHITECTURE §6.1) |
| `processing_runs` | `run_id` UUID, `component` (M3: `m3_scanner`), `component_version`, `rule_set_ids` (null di M3), `settings` JSON (M3: versi pola dugaan nama file/folder, batas scan, mode dan batas waktu `PdfInspector`), `started_at`, `finished_at` | **Dimajukan dari M5** (keputusan OQ-02, 2026-12-11) dengan kolom yang sama; M5 memakainya tanpa migrasi ulang. Semua `run_id` di M3 (segmen, penugasan mesin, lokasi) merujuk tabel ini |
| `source_scans` | `scan_id` UUID, `source_id`, `submission_id`, `run_id`, `status` (§2.13), `full_rehash`, `requested_at`, `started_at`, `finished_at`, `cancel_requested_at`, `files_seen`, `documents_new`, `documents_reused`, `locations_new`, `locations_changed`, `locations_missing`, `files_unreadable`, `files_skipped`, `error_code`; FK komposit (`source_id`, `submission_id`) → `sources` | Baru (keputusan OQ-01). Tanpa path dan nama file. Satu `processing_runs` per scan |

Yang **dipakai** fungsi M3 dari tabel di atas: pengajuan dan relasinya, sumber, scan dan run-nya, registrasi dokumen dan lokasi (termasuk riwayat per path), kerangka halaman, satu segmen per file, episode dan berkas dugaan, penugasan usulan dari nama file, profil petugas, keputusan `assign`/`confirm` atas penugasan segmen, `merge` atas episode, penutupan pengajuan (tindakan petugas yang diaudit), dan audit. Aksi lain (`override`, `mark_na`, `split`, konfirmasi berkas) baru dipakai di M6 dan M9.

### 2.4 Tabel milestone berikutnya
| Tabel | Milestone | Kolom rancangan |
|---|---|---|
| `recap_imports` | M4 | `import_id`, `submission_id`, `sha256`, `format` (txt/xlsx), `parser_version`, `row_count`, `imported_at`, `superseded_by` |
| `recap_rows` | M4 | `row_id`, `import_id`, `row_no`, kolom ternormalisasi (SEP, No. Kartu, No. RM, tanggal masuk/keluar, kode INA-CBG, tarif INA-CBG, tarif RS, Top Up bila ada), `raw` JSON. Kolom final setelah contoh rekap (Q-19) |
| `processing_runs` | **M3** (dimajukan, lihat §2.3) | Kolom sama; M5 menambah baris run ekstraksi |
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
- **Append-only** untuk `review_decisions`, `decision_basis`, `audit_events`, `segment_assignments`, `submission_links`, `episode_links`: repository hanya menyediakan insert.
- **Tidak dihapus, kolom identitas tetap** untuk `claim_submissions`, `sources`, `documents`, `document_locations`, `episodes`, `claims`, `document_segments`, `processing_runs`, `source_scans`. Kolom yang boleh di-update dibatasi (mis. `document_locations`: hanya `last_seen_at`, `is_present`, `mtime_ns`; `source_scans`: status, waktu, hitungan, `error_code`; `claim_submissions`: status, penutupan) dan tidak diberi index. Tidak ada `DELETE` atas tabel M3. DuckDB tidak memiliki trigger, sehingga larangan update/delete ditegakkan di lapisan repository dan diuji (test memastikan tidak ada jalur update/delete).
- **Temuan dan fakta berversi:** perhitungan ulang menulis baris baru dengan `run_id` baru dan menandai yang lama `is_current=false`. Baris lama tidak dihapus.
- **Pengajuan `closed`:** lihat §2.8.
- Semua tulis tetap lewat `DatabaseWriter` (ADR-05).
- **Penerapan (M3.2).** Daftar tabel append-only dan kolom yang boleh di-update ada di `backend/app/repositories/m3_write_rules.py` (sumber tunggal; mengubahnya berarti mengubah bagian ini). Fungsi repository yang menulis diberi dekorator `@writer_only` dan menolak berjalan di luar tugas `DatabaseWriter` (`WriteOutsideWriterError`). `tests/unit/test_write_rules.py` memindai semua string SQL di `backend/app/` dan gagal bila ada `DELETE`/`TRUNCATE`/`DROP` atas tabel M3, `UPDATE` (termasuk upsert) atas tabel append-only, `UPDATE` kolom di luar daftar (mis. `document_locations.document_id`), SQL tulis tabel M3 di luar modul repository pemiliknya atau di luar fungsi `@writer_only`, nama tabel yang diformat ke SQL, pemanggilan fungsi tulis repository di luar tugas writer, atau `DPRSError` yang dibentuk dari teks exception. Test negatif membuktikan setiap aturan benar-benar menolak (AC-32).
- Repository M3.2: `audit.py` (`audit_events`, `audit_key_versions`), `locations.py` (rantai lokasi per path, §2.7), `assignments.py` (rantai penugasan per pasangan, §2.10). Repository tabel lain dibuat bersama slice yang memakainya (M3.3–M3.6) dan harus didaftarkan sebagai pemilik di `m3_write_rules.OWNERS`.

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

### 2.7 Nama file, lokasi, dan riwayat per path
- `documents` menyimpan identitas **konten** (SHA-256, ukuran, jumlah halaman). Nama file, path relatif, dan dugaan dari nama file/folder disimpan per baris `document_locations`.
- Konten identik dengan nama berbeda (mis. diganti nama oleh faskes, atau dikirim ulang di pengajuan lain) = satu `document_id` dengan beberapa lokasi. Semua lokasi tetap tercatat (`first_seen_at`, `last_seen_at`, `is_present`) dan tidak pernah dihapus, sehingga setiap nama yang pernah dipakai dapat ditelusuri per pengajuan dan per sumber.
- **Riwayat per path (keputusan OQ-09, 2026-12-11).** Satu baris lokasi = satu konten pada satu (`source_id`, `relative_path`). Bila scan menemukan isi yang berbeda di path yang sama, DPRS **tidak** mengubah `document_id` baris lama. Baris lama ditandai `is_present=false`, lalu baris baru dibuat untuk konten baru dengan `replaces_location_id` = baris lama. Riwayat "konten apa yang pernah ada di path ini, dan kapan" tetap utuh.
- **Satu rantai dan satu lokasi terkini per path.** Lokasi terkini untuk (`source_id`, `relative_path`) = baris path itu yang tidak dirujuk `replaces_location_id` baris lain. Seperti penugasan, UNIQUE(`replaces_location_id`) hanya mencegah percabangan dan **tidak** mencegah dua baris awal (`replaces_location_id` null) untuk path yang sama. Invarian dijamin oleh:
    1. Semua penulisan `document_locations` hanya lewat satu fungsi repository di dalam tugas `DatabaseWriter` (test statis menolak `INSERT INTO document_locations` di tempat lain).
    2. Di transaksi yang sama, sebelum insert, writer membaca kepala rantai path itu.
    3. Baris awal hanya dibuat bila path itu belum memiliki baris sama sekali.
    4. Baris pengganti wajib merujuk kepala rantai terkini dengan `source_id` dan `relative_path` yang sama; bila tidak, tugas batch dibatalkan dan dicatat sebagai kegagalan batch (scan `completed_with_errors`).
    5. UNIQUE(`replaces_location_id`) sebagai pengaman terakhir.
    6. Tidak ada FK self-reference (snapshot gagal, §2.15 spike 4). Rujukan selalu dihitung writer dari path yang sama, tidak pernah diterima dari pemanggil; `locations.broken_references()` mendeteksi rujukan ke baris yang tidak ada atau path lain (diuji, termasuk baris yang sengaja ditulis melewati repository).
- **File hilang lalu muncul kembali dengan konten yang sama** di path yang sama: baris terkini (kepala rantai) diaktifkan kembali (`is_present=true`, `last_seen_at`, `mtime_ns`), tanpa baris baru.
- **File muncul dengan konten berbeda** (setelah hilang atau tanpa hilang): baris baru untuk konten baru dengan `replaces_location_id` = kepala rantai; kepala lama `is_present=false`. Bila konten itu sama dengan konten yang pernah ada lebih awal di rantai (A → B → A), tetap baris baru yang merujuk kepala terkini, sehingga urutan kejadian terjaga.
- `run_id` lokasi = run scan (`processing_runs`, satu per `source_scans`) yang **membuat** baris itu; tidak berubah. Scan berikutnya yang memperbarui `last_seen_at`/`is_present` tercatat lewat hitungan `source_scans` dan audit event scan, bukan lewat kolom per baris.
- Test: dua pembuatan awal untuk path yang sama (dalam satu batch, dua batch, dan dua scan) menghasilkan satu baris awal; file hilang lalu muncul dengan konten sama mengaktifkan kembali baris yang sama; file muncul dengan konten berbeda membuat baris pengganti; pemeriksaan invarian `count(kepala rantai) = 1` per path.
- Pemindahan file ke path lain = lokasi baru (rantai baru) untuk `document_id` yang sama; lokasi lama `is_present=false`.
- Hubungan "dokumen B menggantikan dokumen A" tidak disimpan di `documents`, karena konten yang sama dapat menggantikan konten berbeda di path berbeda. Hubungan itu dibaca dari rantai lokasi.
- Dugaan (`hints`) melekat pada lokasi, karena dua nama file untuk konten yang sama dapat memberi dugaan SEP yang berbeda. Perbedaan dugaan antar-lokasi untuk satu dokumen menjadi temuan `assignment` (M8) atau tampil sebagai peringatan di UI M3, tidak dipilih diam-diam.
- Nama file tersedia untuk petugas di UI lokal; tidak pernah masuk log, `audit_events`, pesan error, atau nama file keluaran (ARCHITECTURE §6.2).

### 2.8 Pengajuan tertutup
- `closed` adalah status akhir dan tidak dapat dibuka kembali. Penutupan membutuhkan profil petugas terpilih dan aktif (`closed_by_profile_id`), kunci audit yang tersedia, dan dicatat di `audit_events` (`status_before`/`status_after`).
- Scan yang sedang berjalan saat pengajuan ditutup berhenti pada batch berikutnya dengan status `failed`, `error_code=SUBMISSION_CLOSED` (§2.13). Batch yang sudah dikomit sebelum penutupan tetap.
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
- **Lingkup pengajuan (ADR-50).** Setiap baris penugasan membawa `submission_id` (wajib, juga untuk `unassigned`). Penugasan di satu pengajuan tidak pernah menggantikan penugasan di pengajuan lain. Dokumen yang terdaftar di dua pengajuan memiliki segmen yang sama dan dua rantai penugasan terpisah.
- **Berkas dari pengajuan yang sama.** Bila `claim_id` terisi, `claims.submission_id` harus sama dengan `segment_assignments.submission_id`. Ditegakkan di fungsi writer (transaksi membaca `claims` lalu menolak bila berbeda) dan diuji; FK komposit (`claim_id`, `submission_id`) → `claims` (UNIQUE(`claim_id`, `submission_id`)) dideklarasikan bila spike DuckDB 2.0.1 di M3.2 membuktikan perilakunya benar untuk `claim_id` null.
- **Segmen milik pengajuan.** Penugasan hanya dibuat untuk segmen yang dokumennya memiliki lokasi di sumber pengajuan itu (dicek di writer).
- Setiap baris penugasan memiliki tepat satu dari `run_id` (usulan mesin: `proposed`, atau `unassigned` bila tidak ada dugaan SEP yang dapat dipakai) atau `decision_id` (tindakan petugas).
- **Satu penugasan aktif per (`segment_id`, `submission_id`) (invarian ADR-50).** Penugasan aktif = baris dengan pasangan itu yang tidak dirujuk `replaces_assignment_id` baris lain. DuckDB tidak memiliki partial unique index, sehingga constraint database **saja tidak cukup**: UNIQUE(`replaces_assignment_id`) hanya mencegah satu baris digantikan dua kali, tetapi tidak mencegah dua baris awal (`replaces_assignment_id` null) untuk pasangan yang sama. Invarian dijamin oleh kombinasi berikut:
    1. **Satu jalur tulis.** Semua penulisan `segment_assignments` (usulan mesin dari scan dan keputusan petugas) hanya lewat satu fungsi repository `append_assignment(cur, …)` yang dipanggil di dalam tugas `DatabaseWriter`. Test statis menolak `INSERT INTO segment_assignments` di tempat lain.
    2. **Periksa lalu tulis dalam transaksi yang sama.** Di dalam tugas writer yang sama, sebelum insert, fungsi itu membaca penugasan aktif pasangan (`segment_id`, `submission_id`). Karena writer adalah satu thread dan pemeriksaan serta insert berada dalam satu transaksi, tidak ada penulisan lain yang dapat menyisip di antaranya.
    3. **Baris awal hanya bila belum ada baris sama sekali.** Baris dengan `replaces_assignment_id` null hanya boleh dibuat bila pasangan itu belum memiliki baris apa pun (aktif maupun tergantikan). Usulan mesin untuk pasangan yang sudah punya penugasan **tidak** ditulis (scan ulang tidak membuat usulan baru; perbedaan hasil mesin menjadi temuan di M8).
    4. **Pengganti wajib merujuk kepala rantai.** Baris dengan `replaces_assignment_id` terisi wajib merujuk penugasan yang **saat itu aktif** dengan `segment_id` dan `submission_id` yang sama. Bila yang dirujuk sudah tergantikan, milik pasangan lain, atau tidak ada, transaksi dibatalkan dengan `409 STALE_BASIS` (atau `422 DECISION_INVALID` bila pasangannya berbeda).
    5. **UNIQUE(`replaces_assignment_id`)** sebagai pengaman terakhir terhadap percabangan.
    6. **Tanpa FK self-reference** (snapshot gagal, §2.15 spike 4). `append_assignment` menolak rujukan ke baris yang tidak ada atau milik pasangan lain (`DECISION_INVALID`, diuji); `assignments.broken_references()` memeriksa data yang tersimpan.
- Hasilnya satu rantai linear per pasangan, dan tepat satu penugasan aktif per pasangan yang memiliki penugasan. Berlaku sama untuk `proposed`, `confirmed`, dan `unassigned`.
- Query penugasan aktif: `SELECT a.* FROM segment_assignments a WHERE a.segment_id = ? AND a.submission_id = ? AND NOT EXISTS (SELECT 1 FROM segment_assignments n WHERE n.replaces_assignment_id = a.assignment_id)`, didukung index(`segment_id`, `submission_id`) dan UNIQUE(`replaces_assignment_id`).
- Pemeriksaan invarian untuk test: `SELECT segment_id, submission_id, count(*) FROM (<penugasan aktif semua pasangan>) GROUP BY 1, 2 HAVING count(*) <> 1` harus kosong, dan setiap pasangan yang memiliki baris harus memiliki tepat satu baris awal. Test negatif mencoba membuat baris awal kedua untuk pasangan yang sudah punya penugasan `proposed`, `confirmed`, atau `unassigned` (lewat scan ulang dan lewat pemanggilan repository langsung) dan memastikan penolakan tanpa baris baru.
- Setiap perubahan manual (konfirmasi usulan, pindah ke berkas lain, lepas menjadi `unassigned`, penugasan karena penggabungan episode) menulis **dalam satu transaksi**: satu `review_decisions` (aksi `assign` atau `confirm`, target = penugasan yang digantikan atau segmen), satu baris `segment_assignments` baru dengan `decision_id` itu, `submission_id` yang sama, dan `origin=manual` bila petugas mengubah tujuan, serta satu `audit_events` (`entity_type=segment_assignment`, `entity_id` = penugasan baru, `decision_id` sama). Alasan petugas opsional.
- Inilah arti "baris lama dinonaktifkan" pada ADR-43: baris lama menjadi tidak aktif karena digantikan, tanpa update pada baris itu. Usulan mesin dari run baru **tidak** menggantikan penugasan yang sudah dikonfirmasi petugas; perbedaannya menjadi temuan.

### 2.11 Dasar keputusan: run dan temuan
- Setiap keputusan atas hasil pemeriksaan menyimpan `basis_run_id` (run validasi M8 yang dilihat petugas) dan daftar temuan atau fakta yang menjadi dasarnya di `decision_basis` (ID temuan beserta `run_id`-nya).
- Keputusan **tidak berpindah** ke run berikutnya. Bila pemeriksaan ulang menghasilkan run baru, keputusan lama tetap tersimpan dan terlihat sebagai riwayat, tetapi tidak mengonfirmasi temuan run baru: status akhir berkas kembali `unreviewed` (§2.6), dan temuan baru tampil terbuka. `finding_key` hanya dipakai untuk menampilkan keputusan sebelumnya atas temuan yang setara sebagai rujukan.
- Konfirmasi massal (M9) menyimpan `basis_run_id` per berkas saat pratinjau; eksekusi menolak berkas yang run validasinya berubah setelah pratinjau (ADR-44).
- Keputusan M3 (penugasan segmen, penggabungan episode) merujuk penugasan atau episode yang dilihat petugas lewat `decision_basis`; `basis_run_id` diisi bila dasar keputusannya hasil run mesin.

### 2.12 Isi `audit_events`
- Hanya ID (UUID), kode aksi, kode status, kunci field, HMAC nilai, versi kunci, dan rujukan `decision_id`/`run_id`/`bulk_action_id`.
- Tidak pernah: No. SEP, No. RM, No. Kartu, NIK, nama, tanggal lahir, nama file, path, teks halaman, atau alasan bebas petugas (alasan disimpan di `review_decisions.reason`, dirujuk lewat `decision_id`).
- `hmac_key_version` wajib setiap kali kolom HMAC terisi, sehingga audit lama tetap diketahui versi kuncinya setelah rotasi atau kehilangan kunci (ARCHITECTURE §6.1).

### 2.13 Status dan pembatalan scan (keputusan OQ-01, 2026-12-11)
Scan dijalankan oleh **satu worker scan lokal**: satu thread latar belakang di dalam satu proses backend. Pada satu waktu paling banyak satu scan berstatus `running`; scan lain menunggu `queued` (FIFO). Tidak ada worker di proses lain.

| Status | Arti | Berikutnya |
|---|---|---|
| `queued` | Dicatat, menunggu worker | `running`, `cancelled`, `interrupted` |
| `running` | Worker menelusuri dan mendaftarkan file | `cancel_requested`, `completed`, `completed_with_errors`, `failed`, `interrupted` |
| `cancel_requested` | Pembatalan diminta; worker berhenti di titik aman berikutnya | `cancelled`, `interrupted` |
| `completed` | Penelusuran selesai tanpa file yang gagal | akhir |
| `completed_with_errors` | Selesai, sebagian file tidak terbaca atau dilewati (`files_unreadable`, `files_skipped`, `error_code` mis. `PDF_INSPECTOR_SATURATED`) | akhir |
| `failed` | Berhenti karena sebab yang menghentikan seluruh scan (`SOURCE_UNAVAILABLE`, `SUBMISSION_CLOSED`, error tak terduga) | akhir |
| `cancelled` | Berhenti atas permintaan | akhir |
| `interrupted` | Backend berhenti saat scan `queued`, `running`, atau `cancel_requested`; ditetapkan saat startup berikutnya | akhir |

Aturan pembatalan dan penghentian:
- `POST /scans/{id}/cancel` pada `queued` → langsung `cancelled`. Pada `running` → `cancel_requested` (`cancel_requested_at` diisi). Pada `cancel_requested` atau `cancelled` → mengembalikan status saat ini (idempoten). Pada status akhir lain → `409 SCAN_NOT_CANCELLABLE`.
- Worker memeriksa permintaan batal **di antara file dan sebelum setiap batch**. Batch yang sedang dikomit selesai atau gagal secara atomik; tidak ada batch separuh.
- Batch yang sudah dikomit **tidak dibatalkan** (tidak ada penghapusan). Dokumen, lokasi, segmen, dan penugasan dari batch itu tetap, sama dengan scan yang terputus. Scan berikutnya bersifat idempoten (get-or-create, rantai lokasi) dan melengkapi sisanya.
- Penandaan lokasi hilang (`is_present=false`) **hanya** dijalankan setelah penelusuran lengkap berhasil (`completed` atau `completed_with_errors`). Scan `cancelled`, `failed`, atau `interrupted` tidak menandai lokasi hilang, agar penelusuran yang tidak lengkap atau drive yang dilepas tidak membuat lokasi tampak terhapus.
- Pengajuan `closed`: permintaan scan baru ditolak `409 SUBMISSION_CLOSED`; scan yang berjalan berakhir `failed` dengan `error_code=SUBMISSION_CLOSED` pada batch berikutnya.
- Startup: semua scan `queued`, `running`, atau `cancel_requested` diubah menjadi `interrupted` (tidak ada pekerjaan otomatis saat startup). User menjalankan scan baru bila perlu.
- Setiap perubahan status scan menulis audit event (`scan.requested`, `scan.started`, `scan.cancel_requested`, `scan.finished` dengan status akhir dan hitungan saja). Pembatalan oleh petugas mencatat profil terpilih bila ada; scan tidak mensyaratkan profil.

### 2.14 Siklus status pengajuan (keputusan OQ-06, 2026-12-11)
| Dari | Ke | Pemicu | Syarat |
|---|---|---|---|
| (baru) | `open` | `POST /submissions` | – |
| `open` | `in_review` | **Otomatis** dalam transaksi keputusan petugas pertama atas pengajuan itu | Sama dengan syarat keputusan (profil, kunci audit) |
| `open`, `in_review` | `closed` | `POST /submissions/{id}/close` | Profil terpilih aktif, kunci audit tersedia |
| `closed` | – | – | Terminal (§2.8) |

`draft` tetap ada di enum untuk penggunaan berikutnya tetapi tidak pernah dipakai di M3. Tidak ada endpoint untuk mengubah status secara manual selain penutupan. Setiap perubahan status ditulis sebagai audit event dengan `status_before`/`status_after`.

### 2.15 Spike DuckDB 2.0.1 untuk skema M3 (M3.2, 2026-12-11)
Eksperimen terisolasi pada file DuckDB sementara, dijalankan ulang di setiap CI (Ubuntu dan Windows) oleh `backend/tests/integration/test_duckdb_spikes.py`. Versi: DuckDB **2.0.1** (Python).

| Spike | SQL inti | Hasil aktual | Implikasi desain |
|---|---|---|---|
| 1. `UPDATE` kolom tanpa index | Tabel dengan PK, FK, UNIQUE(`replaces_location_id`) dan index(`source_id`, `relative_path`); `UPDATE loc SET is_present=…, last_seen_at=…, mtime_ns=…`; dua kali pada baris yang sama dalam satu transaksi, lalu `INSERT` baris pengganti yang merujuknya; `UPDATE` massal 5.000 baris; `UPDATE` kolom non-kunci tabel induk FK (`claim_submissions.status`, `processing_runs.finished_at`) sebelum dan sesudah `INSERT` anak dalam transaksi yang sama | Semua berhasil; data utuh setelah `CHECKPOINT` dan buka ulang; pembaca dengan transaksi terbuka tetap melihat snapshot lamanya | Kolom yang dapat berubah (§2.5) aman di-update selama tidak ber-index dan tidak menjadi FK/UNIQUE. Migrasi 0002 menjaga aturan itu (diuji `test_updatable_columns_have_no_index_unique_or_fk`) |
| 2. UNIQUE dengan banyak `NULL` | `replaces UUID UNIQUE`; 1.000 baris `NULL`; pengganti kedua untuk baris yang sama; UNIQUE(x, y) dengan (1, NULL) dua kali | 1.000 `NULL` diterima; pengganti kedua ditolak `ConstraintException` (juga di dalam transaksi dan setelah buka ulang); dua baris awal (`NULL`) untuk pasangan yang sama **diterima**; (1, NULL) dua kali diterima | UNIQUE(`replaces_*`) hanya mencegah percabangan, tidak mencegah baris awal ganda. Satu penugasan aktif dan satu lokasi terkini **harus** dijamin writer (§2.7, §2.10); sudah diterapkan di `assignments.py`/`locations.py` dan diuji |
| 3. FK komposit dengan kolom nullable | `FOREIGN KEY (claim_id, submission_id) REFERENCES claims (claim_id, submission_id)` dengan UNIQUE(`claim_id`, `submission_id`) di `claims` | `claim_id` NULL diterima; berkas di pengajuan yang sama diterima; berkas pengajuan lain dan berkas yang tidak ada ditolak; berkas dan penugasan dalam satu transaksi berhasil; `DELETE` berkas yang dirujuk ditolak; perilaku sama setelah buka ulang | FK komposit dideklarasikan di `segment_assignments` sebagai pengaman database untuk ADR-50, di samping pemeriksaan writer (`DECISION_INVALID`) |
| 4. FK self-reference untuk rantai riwayat (review PR #5) | `replaces_id UUID UNIQUE REFERENCES chain (id)`; insert awal dan pengganti; rujukan menggantung; `UPDATE` baris yang dirujuk; pengganti untuk baris yang dibuat di transaksi yang sama; lalu `EXPORT DATABASE … (FORMAT parquet)` dan `COPY FROM DATABASE … TO snap` | Insert, `UPDATE`, dan transaksi berhasil; rujukan menggantung ditolak. Namun `EXPORT DATABASE` gagal (`BinderException`: FK self-reference tidak didukung untuk ekspor) dan `COPY FROM DATABASE` gagal (pelanggaran FK saat menyalin baris massal). Tanpa FK, keduanya berhasil | **Tidak** dideklarasikan pada `replaces_location_id` dan `replaces_assignment_id`: snapshot (fitur M1, `app/db/snapshot.py`) harus tetap berfungsi. Rujukan ditegakkan repository dan diperiksa `broken_references()` (§2.7, §2.10); test snapshot dengan seluruh tabel M3 terisi, termasuk rantai pengganti |
| 5. FK komposit `source_scans` → `sources` (review PR #5) | UNIQUE(`source_id`, `submission_id`) di `sources`; `FOREIGN KEY (source_id, submission_id) REFERENCES sources (source_id, submission_id)`; 50× `UPDATE` status dan hitungan; buka ulang; `EXPORT DATABASE` | Pasangan cocok diterima; sumber milik pengajuan lain ditolak; `UPDATE` status/hitungan dan ekspor berhasil | Dideklarasikan di migrasi 0002. Kolom FK tidak termasuk kolom yang dapat di-update (§2.5) |

Spike 1–3 dan 5 tidak mengharuskan perubahan rancangan. Spike 4 membatasi penegakan rantai riwayat ke repository (bukan FK database).

## 3. Migrasi
- File: `backend/migrations/NNNN_nama.sql` (berurutan tanpa celah). Runner: `app/db/migrations.py`.
- Saat backend start: migrasi yang belum diterapkan dijalankan **satu transaksi per file** (DDL DuckDB transaksional), beserta hook Python bila ada (mis. `instance_id`), lalu dicatat di `schema_migrations`.
- **Backup otomatis**: bila DB sudah berisi skema dan ada migrasi baru, file DB ditutup lalu disalin ke `data/backups/dprs-<waktu>-before-<versi>.duckdb` **sebelum** migrasi dijalankan.
- Pengaman: checksum file migrasi yang sudah diterapkan harus sama (migrasi lama tidak boleh diedit); DB dengan versi skema lebih baru dari kode ditolak; migrasi gagal di-rollback seluruhnya.
- Mengubah tipe kolom ber-index: dalam satu migrasi `CREATE TABLE x_new …; INSERT INTO x_new SELECT …; DROP TABLE x; ALTER TABLE x_new RENAME TO x;` lalu buat ulang index.
- Test wajib untuk setiap migrasi baru: DB kosong → terbaru; DB versi sebelumnya (dengan data) → terbaru tanpa kehilangan data; idempoten.
- **0002 `claim_submission_foundation` (M3.2):** 19 tabel M3, tanpa hook Python (kunci audit dibuat saat startup, bukan di migrasi). DB M1 yang sudah berisi skema otomatis di-backup ke `before-0002`. Diuji: DB kosong → v2; DB M1 berisi data → v2 dengan `instance_id`, `settings`, dan struktur tabel M1 tetap; idempoten (juga setelah restart); 0002 gagal di tengah → rollback ke v1 tanpa satu pun tabel M3; checksum 0002 diubah → ditolak; DB versi lebih baru → ditolak; constraint (36 kasus negatif, termasuk scan dengan pasangan sumber/pengajuan yang salah, dan satu baris valid per tabel); kedua format snapshot dengan seluruh tabel M3 terisi.
- **Catatan selama review PR:** file 0002 masih dapat berubah sampai PR M3.2 di-merge. Jangan menjalankan branch ini pada database berisi data kerja; bila sempat, pulihkan `data/backups/dprs-*-before-0002.duckdb` sebelum memakai versi yang di-merge (checksum berbeda akan ditolak).

## 4. Backup dan snapshot
| Kebutuhan | Cara | Kapan |
|---|---|---|
| Analisis di luar DPRS **saat DPRS berjalan** | Tombol **Buat snapshot** di UI, atau `POST /api/v1/system/snapshots` `{"format":"duckdb"}` / `{"format":"parquet"}` | Kapan saja; konsisten (satu transaksi, lewat writer) |
| Analisis saat DPRS **mati** | Buka `data/dprs.duckdb` langsung (sebaiknya read-only), atau `uv run python -m app.cli snapshot [--format parquet]` | Setelah backend berhenti normal |
| Backup manual | `uv run python -m app.cli backup` → `data/backups/dprs-<waktu>-manual.duckdb` | Backend mati |
| Backup sebelum migrasi | Otomatis | Saat start dengan migrasi baru |
| Backup kunci audit (M3.2) | `uv run python -m app.cli keys-backup <folder>` → `<folder>/dprs-audit-keys-<waktu>/` berisi semua `audit-hmac-v<N>.key` + `manifest.json` (versi, sidik, dan status verifikasi; tanpa isi kunci). Folder tujuan wajib absolut, sudah ada, dapat ditulisi, dan **di luar** `DPRS_DATA_DIR`. Hasil: `verified` (exit 0), `incomplete` (exit 3), `unverified` (exit 4, backend berjalan); rincian dan prosedur restore: ARCHITECTURE §6.1 | Setelah start pertama M3 dan setelah rotasi, dengan backend **berhenti** agar hasilnya `verified`. Saat backend berjalan hasilnya `unverified` |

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
| 2026-12-11 | v0.6.1 | Review PR #5: FK komposit `source_scans` → `sources` + UNIQUE(`source_id`, `submission_id`); rantai riwayat tanpa FK self-reference beserta alasan dan penegakan repository (§2.3, §2.7, §2.10); spike 4–5 (§2.15); status verifikasi `keys-backup` (§4) |
| 2026-12-11 | v0.6 | M3.2: tabel M3 diterapkan oleh migrasi 0002 (§2.3, §3); nama kolom final (`occurred_at`, `mtime_ns`, `root_path`); FK komposit penugasan dideklarasikan; aturan tulis diterapkan di `m3_write_rules.py` + `@writer_only` + test statis (§2.5); hasil spike DuckDB (§2.15); backup kunci audit (§4) |
| 2026-12-11 | v0.5 | Keputusan Tahap 1 M3: ADR-50, `segment_assignments.submission_id` wajib dan penugasan aktif per (`segment_id`, `submission_id`) dengan UNIQUE(`replaces_assignment_id`) (§2.10); riwayat lokasi per path lewat baris baru + `replaces_location_id`, `documents.supersedes` dihapus dari rancangan (§2.7); `processing_runs` dimajukan ke M3; `source_scans` dengan status dan pembatalan (§2.13); siklus status pengajuan (§2.14); `sep_origin` mencakup `folder_name`; `read_error_code` M3; profil terpilih di `settings`; setelah review PR #4: penegakan satu penugasan aktif per pasangan dan satu rantai lokasi per path oleh writer (periksa dan tulis dalam satu transaksi, baris awal tunggal, pengganti merujuk kepala rantai) beserta test negatif; `run_id` lokasi wajib |
| 2026-12-10 | v0.4 | Revisi setelah review PR #3: `file_name` dan dugaan pindah ke `document_locations` (§2.7); istilah pengajuan vs berkas klaim (§2.2); pengajuan `closed` (§2.8); episode tanpa SEP tidak dideduplikasi otomatis, `episode_links` (§2.9); `segment_assignments` tanpa update (`replaces_assignment_id`) dan relasinya dengan keputusan dan audit (§2.10); `basis_run_id` + `decision_basis` (§2.11); `audit_key_versions`; batas fondasi M3 (§2.3) |
