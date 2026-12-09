# DPRS — Database (DuckDB)

Status: v0.2 · Engine: **DuckDB 2.0.1 (LTS)**, dipatok tepat di `backend/pyproject.toml` (`duckdb==2.0.1`) dan `backend/uv.lock`.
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
| Tabel | Milestone | Fungsi |
|---|---|---|
| `schema_migrations` | M1 ✅ | version, name, checksum (SHA-256 file SQL), duckdb_version, applied_at |
| `app_meta` | M1 ✅ | key/value fakta instalasi; `instance_id` (UUIDv7, dibuat sekali oleh migrasi 0001) |
| `settings` | M1 ✅ (dipakai M7) | key, value `JSON`, updated_at |
| `sources` | M3 | Folder input terdaftar: `source_id` UUID, path absolut lokal (tidak pernah keluar dari API), label |
| `hospitals` | M3 | Kode RS dari nama folder, display_name |
| `documents` | M3 | `document_id` UUID PK, `sha256` UNIQUE, size_bytes, page_count, file_name, sep_number, hospital_id, service_type (RJ/RI/UNKNOWN), metadata_origin, is_suspicious, status, revision, supersedes, error, timestamps |
| `document_locations` | M3 | document_id, source_id, relative_path, size_bytes, mtime, last_seen_at, is_present. UNIQUE(source_id, relative_path) |
| `pages` | M4 | (document_id, page_no) PK, method (native/ocr/none), reason, signals JSON, char_count, ocr_confidence, status, attempts, duration_ms, error. Teks di `documents/<id>/pages/` |
| `jobs` | M4 | `job_id` UUID, status, totals, snapshot pengaturan (JSON), timestamps |
| `job_items` | M4 | job_id, document_id, status, attempts, last_error, started_at, finished_at |
| `activity_log` | M4 | Aktivitas untuk dashboard (tanpa isi dokumen), insert berkelompok |
| `doc_types`, `doc_type_rules`, `page_classifications` | M5b | Aturan kelengkapan dan hasil klasifikasi per halaman |
| `recap_imports`, `recap_rows` | M8 | Impor rekap (via `read_csv` bawaan / openpyxl untuk xlsx) |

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

Hasil snapshot: `data/snapshots/<id>/dprs-snapshot.duckdb` (buka dengan **DuckDB 2.0.x**) atau `data/snapshots/<id>/parquet/` (Parquet + `schema.sql` + `load.sql`, dapat dibaca DuckDB versi apa pun, pandas, Power BI), plus `manifest.json` (waktu, versi DuckDB, versi skema). Snapshot tidak pernah diubah oleh DPRS. Hapus snapshot lama secara manual bila tidak diperlukan; snapshot berisi data pasien.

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
