# DPRS — Database (DuckDB)

Status: v0.3 (rancangan entitas pemeriksaan klaim, ADR-40…49, 2026-12-10) · Engine: **DuckDB 2.0.1 (LTS)**, dipatok tepat di `backend/pyproject.toml` (`duckdb==2.0.1`) dan `backend/uv.lock`.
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

### 2.2 Model entitas (ADR-40…46)
Lima unit dibedakan (ADR-43): **file PDF** (`documents`), **halaman** (`pages`), **segmen dokumen** (`document_segments`), **episode pelayanan** (`episodes`, No. SEP, lintas pengajuan), dan **berkas klaim** (`claims`, satu episode dalam satu pengajuan). Pengajuan (`claim_submissions`) adalah entitas induk.

```
facilities 1──* claim_submissions *──* claim_submissions        (lewat submission_links: kind)
                      │1
                      ├──* sources 1──* document_locations *──1 documents 1──* pages
                      │                                                │1
                      ├──* claims *──1 episodes                        └──* document_segments
                      │      │1                                                │1
                      │      └──────────* segment_assignments *────────────────┘
                      └──* recap_imports 1──* recap_rows (M4)   claims.recap_row_id → recap_rows

reviewer_profiles 1──* review_decisions ──→ target (claim | finding | segment_assignment | classification | field | checklist_item)
audit_events: ID entitas + aksi saja (tanpa nilai identitas), menunjuk keputusan/run
```

Aturan relasi:
- Satu `documents` (SHA-256) dapat tercatat di beberapa pengajuan (pengiriman ulang) lewat `sources`/`document_locations` tanpa diekstrak ulang.
- Setiap halaman termasuk tepat satu `document_segments`; segmen tidak melintasi file.
- Satu segmen punya **paling banyak satu** `segment_assignments` aktif; satu berkas dapat menerima segmen dari beberapa file; satu file dapat memuat segmen dari beberapa berkas (ADR-40).
- `claims` unik per (`submission_id`, `episode_id`). Episode yang sama di pengajuan susulan adalah `claims` baru dengan riwayat lewat `episode_id`.
- `claims.service_type` diturunkan dari `claim_submissions.claim_type` (ADR-42); dugaan jenis lain disimpan sebagai temuan, bukan menimpa.

### 2.3 Fondasi yang wajib dibuat di M3
| Tabel | Kolom rancangan | Catatan |
|---|---|---|
| `facilities` | `facility_id` UUID, `code`, `name`, `profile_id` (profil aturan, default `default`) | Menggantikan rencana `hospitals` |
| `claim_submissions` | `submission_id` UUID, `facility_id`, `period` (YYYY-MM), `claim_type` (`RI`/`RJ`, wajib), `kind` (`initial`, `supplement`, `correction`, `resubmission`), `status` (`draft`, `open`, `in_review`, `closed`), `created_at`, `closed_at`, `note` | Pengajuan `closed` tidak dapat diubah (invarian 3) |
| `submission_links` | `from_submission_id`, `to_submission_id`, `kind` (`supplements`, `corrects`, `resubmits`), `created_at`, `decision_id` | Satu pengajuan boleh punya lebih dari satu induk. PK (`from`, `to`, `kind`) |
| `sources` | `source_id` UUID, `submission_id`, path absolut lokal (tidak pernah keluar dari API), label | |
| `documents` | `document_id` UUID PK, `sha256` UNIQUE, `size_bytes`, `page_count`, `file_name`, `read_status` (`pending`, `ok`, `partial`, `failed`), `read_error_code`, `is_small_file`, `revision`, `supersedes`, timestamps | `sep_number`, `hospital_id`, `service_type` **tidak** lagi di tingkat file (ADR-40, ADR-42) |
| `document_locations` | Sesuai rancangan sebelumnya: `document_id`, `source_id`, `relative_path`, `size_bytes`, `mtime`, `last_seen_at`, `is_present`; UNIQUE(`source_id`, `relative_path`) | DOCUMENT_STANDARD §1.3 |
| `pages` (kerangka) | (`document_id`, `page_no`) PK; di M3 hanya baris per halaman dari `page_count` | Kolom ekstraksi diisi di M5 |
| `document_segments` | `segment_id` UUID, `document_id`, `page_from`, `page_to`, `doc_type` (null = belum diklasifikasi), `origin` (`m3_whole_file`, `classifier`, `manual`), `run_id`, `is_current` | M3: satu segmen per file, `origin=m3_whole_file` (invarian 6) |
| `episodes` | `episode_id` UUID, `sep_number` (nullable selama dugaan), `sep_origin` (`file_name`, `content`, `recap`, `manual`), `created_at` | Nomor SEP dari nama file adalah dugaan |
| `claims` | `claim_id` UUID, `submission_id`, `episode_id`, `recap_row_id` (nullable, diisi M4), `created_at`; UNIQUE(`submission_id`, `episode_id`) | Status turunan dihitung, lihat §2.6 |
| `segment_assignments` | `assignment_id` UUID, `segment_id`, `claim_id` (null bila `unassigned`), `status` (`proposed`, `confirmed`, `unassigned`), `origin` (`file_name`, `content_identifier`, `inherited`, `manual`), `confidence` (0–1), `run_id` atau `decision_id`, `is_active`, `created_at`, `replaced_by` | Append-only: perubahan = baris baru + baris lama `is_active=false` (ADR-43) |
| `reviewer_profiles` | `profile_id` UUID, `display_name`, `is_active`, `created_at` | Tidak dihapus bila pernah dipakai (ADR-46) |
| `review_decisions` | `decision_id` UUID, `target_type`, `target_id`, `system_value` JSON, `decided_value` JSON, `action` (`confirm`, `override`, `mark_na`, `assign`, `split`, `merge`), `reason`, `profile_id`, `profile_name_at_decision`, `decided_at`, `supersedes`, `bulk_action_id` | Append-only (ADR-44) |
| `audit_events` | `event_id` UUID, `at`, `actor_type` (`reviewer`, `system`), `actor_ref` (profil atau komponen@versi), `action`, `entity_type`, `entity_id`, `submission_id`, `status_before`, `status_after`, `field_key`, `value_hmac_before`, `value_hmac_after`, `hmac_key_version`, `decision_id`, `run_id`, `bulk_action_id` | Tanpa nilai identitas (ADR-45). Kunci HMAC di `data/keys/` |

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
| `findings` | M8 | `finding_id`, `claim_id`, `category` (`read`, `completeness`, `identity`, `reconciliation`, `extraction_quality`, `duplicate`, `assignment`), `rule_id`, `rule_version`, `severity`, `outcome`, `evidence` JSON (field_id, halaman, segmen), `run_id`, `is_current` |
| `identity_checks` | M8 | `claim_id`, `document_id`, `page_no`, `identifier_type`, `observed_field_id`, `reference_field_id` / `reference_recap_row_id`, `outcome` (`match`, `mismatch`, `not_present`, `unreadable`, `needs_review`), `rule_version`, `run_id` |
| `reconciliation_results` | M8 (dasar), M10 (billing) | `claim_id`, `rule_id`, `rule_version`, `source_kind`, `source_value`, `source_ref`, `compare_kind`, `compare_value`, `compare_ref`, `difference`, `tolerance`, `outcome`, `run_id` (ADR-48) |
| `admin_events` | M11 | `submission_id`, `event` (`bast`, `bakb_due`, `reject`, `return`), `event_date`, `due_date`, `note`, `decision_id` |

### 2.5 Aturan penulisan
- **Append-only** untuk `review_decisions`, `audit_events`, `segment_assignments`, `submission_links`: repository hanya menyediakan insert. DuckDB tidak memiliki trigger, sehingga larangan update/delete ditegakkan di lapisan repository dan diuji (test memastikan tidak ada jalur update/delete).
- **Temuan dan fakta berversi:** perhitungan ulang menulis baris baru dengan `run_id` baru dan menandai yang lama `is_current=false`.
- Pengajuan `closed`: tidak ada insert berkas, segmen, atau penugasan baru ke pengajuan itu; perbaikan lewat pengajuan baru + `submission_links`.
- Semua tulis tetap lewat `DatabaseWriter` (ADR-05).

### 2.6 Status turunan (ADR-44)
| Dimensi | Sumber | Nilai |
|---|---|---|
| Status baca | `documents.read_status` (dari `pages`) | `pending`, `ok`, `partial`, `failed` + kode alasan |
| Kelengkapan | `findings` completeness + keputusan | `not_assessed`, `complete`, `incomplete` |
| Identitas | `identity_checks` + keputusan | daftar lencana / `none` |
| Rekonsiliasi | `reconciliation_results` + keputusan | ringkasan per berkas: `not_assessed`, `match`, `mismatch`, `not_available`, `not_in_recap`, `missing_file` (nilai per hasil sama dengan DOCUMENT_STANDARD) |
| Status akhir berkas | **hanya** `review_decisions` | `unreviewed` ("Belum dikonfirmasi"), `result_confirmed` ("Hasil pemeriksaan dikonfirmasi"), `returned` |

Tidak ada nilai status yang bermakna disetujui, layak bayar, atau keputusan pembayaran (invarian 2).

Kolom `external_ref` untuk DESKON **belum** dibuat; ditambahkan lewat migrasi saat Fase 2 integrasi.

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

Hasil snapshot: `data/snapshots/<id>/dprs-snapshot.duckdb` (buka dengan **DuckDB 2.0.x**) atau `data/snapshots/<id>/parquet/` (Parquet + `schema.sql` + `load.sql`, dapat dibaca DuckDB versi apa pun, pandas, Power BI), plus `manifest.json` (waktu, versi DuckDB, versi skema). Snapshot tidak pernah diubah oleh DPRS. Kunci HMAC audit (`data/keys/`, mulai M3) **tidak** ikut snapshot; prosedur backup manual M3 menyalinnya terpisah (ADR-45). Hapus snapshot lama secara manual bila tidak diperlukan; snapshot berisi data pasien.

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
