# Evaluasi DuckDB sebagai Database Utama DPRS

Status: EVALUASI (belum ada perubahan kode) · 2026-12-09

> **Catatan (2026-12-10):** evaluasi ini adalah catatan historis; keputusannya sudah diterapkan di M1 (ADR-04, ADR-05, ADR-27…29). Nomor milestone disesuaikan dengan roadmap sementara M3–M12 (`PROJECT_STATUS.md`); nomor lama ditandai *penomoran lama*. Hasil uji, angka, dan keputusan tidak berubah.
Versi yang diuji: **DuckDB 2.0.1** (LTS, rilis 20 Nov 2026), Python 3.13, `duckdb-engine` 0.17.0, SQLAlchemy 2.1, Linux. Uji empiris dijalankan di lingkungan pengembangan, bukan di laptop user.

## Ringkasan rekomendasi
**DuckDB layak menjadi satu-satunya database DPRS dengan lima syarat:**
1. **Satu thread penulis** di proses backend (memperketat ADR-05). Semua INSERT/UPDATE lewat antrean penulis; endpoint API hanya membaca.
2. **Commit berkelompok**, bukan satu transaksi per halaman. File teks per halaman tetap menjadi checkpoint utama (tulis atomik), dan DB disinkronkan per dokumen atau tiap ±1 detik. Recovery mencocokkan file halaman di disk dengan status di DB.
3. **Batasi sumber daya DuckDB**: `memory_limit` (mis. 1 GB) dan `threads` (mis. 2) lewat konfigurasi, agar tidak berebut RAM/CPU dengan worker OCR.
4. **Tanpa SQLAlchemy/Alembic**: pakai API Python DuckDB langsung, dengan lapisan repository bertipe dan runner migrasi SQL sederhana.
5. **Ekstensi dimatikan** (`autoinstall/autoload_known_extensions=false`), supaya DuckDB tidak mengunduh apa pun dari internet.

Konsekuensi terbesar yang perlu Anda terima: **selama DPRS berjalan, file database tidak dapat dibuka oleh proses lain**, termasuk DuckDB CLI, DBeaver, atau script analisis Anda, bahkan untuk read-only. Analisis di luar DPRS dilakukan lewat *snapshot* (ekspor DuckDB/Parquet) atau saat DPRS dimatikan.

## 1. Kesesuaian per jenis data

| Data | Karakteristik | Kesesuaian DuckDB | Catatan |
|---|---|---|---|
| Metadata dokumen | ribuan–puluhan ribu baris, sering difilter/diagregasi | ✅ Sangat baik | Filter RS/layanan/status dan agregasi dashboard adalah kekuatan DuckDB |
| Processing jobs / job_items | update status kecil dan sering | ⚠️ Cukup, dengan syarat 1–2 | Update kecil jauh lebih lambat daripada SQLite (lihat §2) |
| Checkpoint per halaman | sangat sering saat batch | ⚠️ Dengan syarat 2 | Checkpoint utama = file halaman; DB diperbarui berkelompok |
| Processing logs / activity | append-only | ✅ Baik bila berkelompok | Insert massal efisien; insert satu per satu lambat |
| Teks hasil ekstraksi per halaman | teks panjang, dicari dan diekspor | ✅ Baik | Kompresi kolom; `ILIKE` pada ratusan ribu halaman cepat; `COPY TO` CSV/Parquet bawaan |
| Rekap, pencocokan (impor rekap M4, pencocokan/validasi M8, rekonsiliasi biaya M10; *penomoran lama: M7/M8*) | join dan agregasi, impor CSV | ✅ Sangat baik | `read_csv` bawaan untuk file rekap. Excel tetap via openpyxl karena ekstensi `excel` perlu diunduh |

## 2. Transaksi dan concurrent write (hasil uji)

| # | Uji | Hasil DuckDB 2.0.1 | Implikasi |
|---|---|---|---|
| 2 | Proses lain membuka **read-only** saat DPRS terbuka | ❌ `Could not set lock on file … Conflicting lock is held` | Tidak ada akses paralel dari tool lain |
| 3 | Proses lain membuka read-write | ❌ ditolak | Worker OCR **tidak boleh** membuka DB (sudah sesuai ADR-05). Efek samping baik: menjalankan DPRS dua kali langsung gagal dengan jelas |
| 7 | 4 thread × 200 transaksi meng-update baris yang sama | ❌ **646 dari 800 konflik** (`TransactionContext Error: Conflict on update!`) | Konkurensi optimistik: penulis paralel saling membatalkan → wajib satu thread penulis |
| 8 | 2.000 transaksi kecil berurutan (insert + update) | **≈280 transaksi/detik** (SQLite WAL di mesin sama: ≈34.000/detik) | Cukup untuk OCR (1–4 halaman/detik), tetapi bisa menjadi hambatan bagi halaman native (puluhan/detik) → commit berkelompok |
| 10 | DDL di dalam transaksi lalu ROLLBACK | ✅ benar-benar dibatalkan | Migrasi dapat atomik |
| 5–6 | Update kolom UNIQUE; delete+insert key sama dalam satu transaksi | ✅ berhasil | Batasan lama DuckDB soal index sudah tidak muncul di 2.0 |
| 11 | Foreign key `ON DELETE CASCADE` | ❌ tidak didukung | Tidak masalah: DPRS tidak menghapus data otomatis; penghapusan eksplisit berurutan |
| 13 | Default `memory_limit` / `threads` | 80% RAM (10,6 GiB di mesin uji) / semua core | **Wajib** dibatasi (syarat 3) |
| 14 | Autoinstall ekstensi | aktif secara default | Matikan (syarat 5) |

Rancangan penulisan yang diusulkan:
```
worker OCR (proses) ──hasil halaman──▶ proses utama
                                         ├─ tulis file halaman (atomik)   ← checkpoint utama
                                         └─ antrean ─▶ DB writer thread ─▶ DuckDB (commit berkelompok)
endpoint API ── cursor baca ──▶ DuckDB (MVCC, tidak memblokir penulis)
```

## 3. SQLAlchemy vs repository langsung
| Opsi | Penilaian |
|---|---|
| SQLAlchemy ORM + `duckdb-engine` | ❌ Tidak direkomendasikan. Dialek dikelola komunitas (0.17), pola *unit of work* ORM menghasilkan banyak statement kecil (titik lemah DuckDB), dan dukungan tipe/fitur tidak lengkap |
| SQLAlchemy Core + `duckdb-engine` | ⚠️ Bisa, tetapi menambah lapisan tanpa banyak manfaat |
| **API `duckdb` Python langsung + repository bertipe** | ✅ **Direkomendasikan**. SQL eksplisit dan berparameter, mudah direview, satu dependensi (`duckdb`, lisensi MIT), mendukung insert massal dari list/Arrow |

Bentuk repository: modul per entitas (`repositories/documents.py`, dst.) berisi fungsi bertipe yang menerima koneksi/cursor dan mengembalikan model Pydantic atau dataclass. Hanya proses utama yang memanggilnya.

## 4. Migrasi skema dan pengujian
Alembic tidak direkomendasikan: perlu kelas impl khusus untuk DuckDB, *batch mode*-nya khusus SQLite, dan DuckDB menolak sebagian operasi ALTER. Dalam uji, `alter_column` gagal dengan `Cannot change the type of this column: an index depends on it`, dan perubahan tipe kolom yang ber-PRIMARY KEY/UNIQUE juga ditolak.

Usulan:
- `backend/migrations/0001_initial.sql`, `0002_….sql`, …; runner ±60 baris yang menerapkan file berurutan dalam **satu transaksi per file** dan mencatat `schema_migrations(version, name, checksum, applied_at)`.
- Checksum mencegah migrasi lama diubah diam-diam.
- Perubahan tipe pada kolom ber-index dilakukan dengan pola **rebuild**: buat tabel baru → salin → hapus lama → ganti nama, dalam satu transaksi.
- Langkah data (mis. membuat `instance_id`) dikerjakan runner setelah SQL (atau `.py` kecil bila perlu).
- Test: (a) migrasi dari DB kosong cocok dengan *snapshot* skema yang di-commit, (b) migrasi idempoten, (c) fixture DB versi sebelumnya di-upgrade tanpa kehilangan data, (d) test konkurensi: penulis tunggal + pembaca paralel tanpa konflik, (e) proses kedua gagal membuka DB dengan pesan jelas.

## 5. Dampak ke M1
| Bagian M1 | Perubahan |
|---|---|
| `pyproject.toml` | hapus `sqlalchemy`, `alembic`; tambah `duckdb>=2.0,<3` (LTS) |
| `app/db/` (`session.py`, `migrate.py`, `base.py`) | diganti `db/connection.py` (koneksi + pengaturan), `db/migrations.py` (runner), `db/writer.py` (penulis tunggal, cukup kerangka di M1) |
| `app/models/` (ORM) | dihapus; skema ada di SQL migrasi |
| `migrations/` Alembic + `alembic.ini` | diganti `migrations/0001_initial.sql` |
| `services/system.py` | query `instance_id` dan cek DB via API DuckDB |
| Config | `DPRS_DB_MEMORY_LIMIT` (default `1GB`), `DPRS_DB_THREADS` (default `2`); file `dprs.duckdb` |
| Test | test pragma WAL diganti test pengaturan DuckDB, lock proses kedua, runner migrasi, dan penulis tunggal |
| Docs | ADR-04/05 direvisi + ADR baru; DATABASE.md (tipe `UUID`, `TIMESTAMPTZ`, `JSON`); ARCHITECTURE; README |
| **Tidak berubah** | API (`/health`, `/system/info`), `openapi.json`, frontend, UUIDv7, storage, skrip dev/check, persyaratan Windows/Tesseract |

Perkiraan: satu sesi kerja, tetap di PR #1, dengan seluruh test dan pemeriksaan dijalankan ulang.

## 6. Windows & Python 3.13
- Wheel resmi `duckdb-2.0.1-cp312-abi3-win_amd64.whl` (ABI stabil, berlaku untuk Python 3.12, 3.13, dan seterusnya). Juga tersedia `win_arm64`. Dipasang oleh `uv sync` ke `.venv` **tanpa Administrator** dan tanpa compiler.
- Locking file di Windows berperilaku sama. Hindari menaruh `DPRS_DATA_DIR` di folder yang disinkronkan OneDrive, dan pertimbangkan pengecualian antivirus, karena keduanya dapat mengunci file DB.
- **Versi DuckDB Anda yang sudah ada:** file yang ditulis DuckDB 2.x mungkin tidak bisa dibuka oleh DuckDB CLI/Python versi 1.x di laptop Anda. Untuk analisis eksternal, gunakan versi DuckDB yang sama atau snapshot Parquet. DPRS memakai DuckDB di `.venv`-nya sendiri dan tidak menyentuh instalasi lain.

## 7. Risiko & trade-off
| Risiko | Dampak | Mitigasi |
|---|---|---|
| Lock eksklusif file | Tidak bisa query DB dari tool lain saat DPRS jalan | Fitur snapshot (`EXPORT DATABASE`/Parquet) sudah tersedia sejak M1 (ADR-29; rencana awal menyebutnya M7); analisis lewat API/laporan |
| Transaksi kecil lambat (~120× lebih lambat dari SQLite) | Hambatan pada halaman native yang cepat | Commit berkelompok; checkpoint berbasis file |
| Konflik write-write | Error acak bila ada dua penulis | Satu thread penulis + test |
| RAM dipakai DuckDB | Berebut dengan OCR | `memory_limit` dan `threads` dibatasi, dipantau di health |
| ALTER terbatas | Migrasi lebih rumit | Pola rebuild, test upgrade |
| Tanpa FTS bawaan | Pencarian isi teks tanpa indeks | `ILIKE` scan cukup untuk skala ini; FTS (ekstensi) hanya bila disetujui dan tersedia offline |
| Format file antar versi besar | Perlu migrasi saat DuckDB 3.x | Pin `duckdb>=2.0,<3` (LTS); upgrade versi lewat ekspor/impor terencana |
| Integrasi DESKON | Tidak ada dampak | DESKON tetap hanya lewat API; tidak mengakses file DB |

## 8. Alternatif yang dipertimbangkan
**Hybrid (SQLite untuk state operasional + DuckDB untuk analitik).** Ini paling cocok secara teknis untuk pola tulis kecil-sering. Namun ada dua database, dua jalur migrasi, dan sinkronisasi di antaranya, sehingga bertentangan dengan prinsip "jangan menambah kompleksitas". Opsi ini **tidak direkomendasikan sekarang**, tetapi bisa menjadi jalan keluar bila benchmark M5 (Extraction Engine; *penomoran lama: M4*) menunjukkan penulisan DB menjadi hambatan nyata.
