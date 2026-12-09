# DPRS — Database (SQLite)

Status: DRAF v0.1. Tabel dibuat bertahap sesuai milestone; kolom dapat berubah lewat migrasi Alembic.

| Tabel | Milestone | Fungsi |
|---|---|---|
| `app_meta` | M1 | Versi skema/aplikasi, `instance_id` (UUID instalasi) |
| `settings` | M1 | Pengaturan yang diubah dari UI (key, value JSON, updated_at) |
| `sources` | M3 | Folder input terdaftar: `source_id` (UUID), path absolut lokal (tidak pernah keluar dari API), label, created_at |
| `hospitals` | M3 | Rumah sakit (code dari nama folder, display_name) |
| `documents` | M3 | Satu baris per konten PDF unik: `document_id` (UUIDv7, UNIQUE, tidak berubah), `sha256` (UNIQUE), size_bytes, page_count, file_name, sep_number, hospital_id, service_type (RJ/RI/UNKNOWN), metadata_origin, is_suspicious, status, revision, supersedes (document_id, nullable), error, timestamps |
| `document_locations` | M3 | Lokasi file: document_id, source_id, relative_path, mtime, last_seen_at, is_present. UNIQUE(source_id, relative_path) |
| `pages` | M4 | Satu baris per halaman: document_id, page_no, method (native/ocr/none), char_count, ocr_confidence, status, duration_ms, error. Teks di `documents/<id>/pages/`. UNIQUE(document_id, page_no) |
| `jobs` | M4 | Batch (`job_id` UUIDv7): status (queued/running/paused/done/cancelled/interrupted), totals, settings snapshot (DPI, bahasa, workers), timestamps |
| `job_items` | M4 | job_id, document_id, status, attempts, last_error, started_at, finished_at |
| `activity_log` | M4 | Aktivitas untuk dashboard (tanpa isi dokumen) |
| `doc_types`, `doc_type_rules` | M5b* | Jenis dokumen dan kata kunci per jenis layanan |
| `page_classifications` | M5b* | Jenis dokumen per halaman, kata kunci yang cocok, override manual |
| `recap_imports`, `recap_rows` | M8* | Impor rekap klaim dan baris per SEP |

\* masuk ruang lingkup (disetujui 2026-12-09), dibuat setelah M5.

Pengaturan koneksi: `PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000;`
Opsional (Q-12): tabel virtual FTS5 `pages_fts` untuk pencarian isi teks.

Catatan: kolom `external_ref` untuk DESKON **belum** dibuat; ditambah lewat migrasi saat Fase 2 integrasi.
