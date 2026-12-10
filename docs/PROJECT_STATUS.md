# DPRS — Project Status

Terakhir diperbarui: 2026-12-10

## Status saat ini
**Fase: Milestone 1 — Project Foundation selesai dan diterima** (Windows acceptance W1–W14 PASS di laptop user, 2026-12-10; PR #1 di-merge ke `main`). Berikutnya: Milestone 2 — UI Skeleton (rencana Tahap 1 disetujui 2026-12-10).

## Milestone
| # | Milestone | Status | Kriteria penerimaan |
|---|---|---|---|
| 0 | Analisis & rancangan | ✅ Disetujui | `ANALISIS_AWAL.md`, `ARCHITECTURE.md`, `DATABASE.md` disetujui |
| 1 | Project Foundation | ✅ Diterima 2026-12-10 (Windows W1–W14 PASS) | Kriteria 1–19 di laporan M1 |
| 2 | UI Skeleton | 🟡 Rencana disetujui | 12 kriteria dari user (2026-12-10): 7 modul dapat dinavigasi, status dari API aktual, empty/error state, **tanpa data atau proses fiktif**, lint/typecheck/build lulus, backend M1 tidak berubah |
| 3 | Claim Submission & Document Input | ⚪ Fondasi | Pengajuan (satu jenis klaim, susulan/koreksi/kirim ulang + `submission_links`, `closed` menolak perubahan), registrasi PDF (konten + lokasi dengan nama file), episode/berkas dugaan tanpa deduplikasi otomatis, satu segmen dugaan per file, profil petugas, keputusan penugasan/penggabungan episode, `audit_events`, kunci HMAC (pembuatan, akses, backup/restore, rotasi) (ADR-40…46) |
| 4 | Recap Import & Coverage | ⚪ | Impor TXT/XLSX e-Klaim berversi, penggabungan, cakupan SEP (luar rekap, rekap tanpa berkas). Menunggu contoh format (Q-19) |
| 5 | Extraction Engine | ⚪ | Native/OCR per halaman (referensi `convert.py` v4), sinyal OCR, antrean, worker adaptif, retry, recovery setelah kill proses, benchmark |
| 6 | Page Classification | ⚪ | Jenis per halaman + keyakinan + bukti, halaman lanjutan, `unknown`, segmentasi, aturan berversi per profil faskes, koreksi petugas |
| 7 | Structured Extraction | ⚪ | Field + halaman sumber (SEP, INA-CBG P0; resume, penunjang P1), semua kemunculan identitas, kandidat ICD, Markdown + `dprs.extraction/1` |
| 8 | Validation | ⚪ | Kelengkapan (checklist berversi), identitas (5 hasil), rekonsiliasi dasar rekap vs INA-CBG, fungsi kriteria "bersih" |
| 9 | Review Workspace & Reporting (**MVP**) | ⚪ | Keputusan petugas, konfirmasi massal dengan 5 pengaman, laporan Excel/CSV/TXT, Dashboard tiga dimensi status |
| 10 | Cost Reconciliation | ⚪ P1 | Billing per profil faskes; hanya komponen yang setara secara definisi (ADR-48) |
| 11 | Claim Administration Tracking | ⚪ P1 | BAST, BAKB, Tolak, Pengembalian, batas waktu, peringatan di layar; tanpa kanal kirim keluar |
| 12 | Monitoring & Integration | ⚪ P2 | PDCA, uji petik, DESKON fase 1 via API, cakupan FKTP bila disetujui |

Roadmap M3–M12 adalah **roadmap sementara** (arah disetujui user 2026-12-10; MVP di M9). Roadmap ini menggantikan M3–M9 lama: Input Manager → M3; Processing Engine → M5; Markdown Engine → M7; Document Classifier (M5b) → M6 + M8; Document Review dan Reporting → M9; Rekap Matching → M4 + M8 + M10; Pengingat → M11 (Telegram tidak diadopsi).

## Keputusan arsitektur pemeriksaan klaim (disetujui 2026-12-10)
Detail dan alasan: `ARCHITECTURE.md` §3.1–§3.3; entitas: `DATABASE.md` §2; kontrak data: `DOCUMENT_STANDARD.md`.

| ID | Keputusan | ADR |
|---|---|---|
| Q-27 | Tidak ada asumsi satu PDF = satu SEP | ADR-40 |
| Q-31 | Susulan, koreksi, kirim ulang = pengajuan baru yang berelasi; tidak menimpa | ADR-41 |
| F-01 (C) | Pengajuan ber-ID sendiri, satu jenis klaim (RI/RJ), `submission_links` | ADR-42 |
| F-02 (D) | Lima unit: file, halaman, segmen, episode SEP, berkas per pengajuan; `segment_assignments` berstatus usulan/dikonfirmasi/belum ditugaskan dengan riwayat | ADR-43 |
| F-03 (C) | Fakta, temuan berversi, keputusan append-only; konfirmasi massal dengan 5 pengaman | ADR-44 |
| F-04 (B) | Audit append-only tanpa nilai identitas; HMAC-SHA256 berkunci per instalasi dengan versi kunci | ADR-45 |
| F-05 (B) | Profil petugas lokal sebagai atribusi, bukan autentikasi | ADR-46 |
| Prinsip 4 | Aturan klinis/koding tidak di DPRS sampai batas DESKON disepakati | ADR-47 |
| Prinsip 5 | Rekonsiliasi hanya pasangan yang setara; tarif INA-CBG ≠ total billing | ADR-48 |

Tujuh invarian lintas milestone: `ARCHITECTURE.md` §3.2.

Fondasi M3 vs fitur berikutnya:
- **M3 (fondasi):** menyiapkan **model data dan kontrak minimal** yang dibutuhkan, bukan mengimplementasikan fungsi M4–M9 sekaligus. Isi: tabel `DATABASE.md` §2.3, aturan append-only (§2.5), nama file per lokasi (§2.7), pengajuan tertutup (§2.8), episode tanpa deduplikasi otomatis (§2.9), keterkaitan penugasan–keputusan–audit (§2.10), kunci HMAC (ARCHITECTURE §6.1), pemilihan profil, dan keputusan M3 (`assign`/`confirm` penugasan segmen, `merge` episode). Kolom yang baru dipakai milestone berikutnya boleh dibuat nullable atau ditambah lewat migrasi saat milestone itu.
- **M4–M9 (fitur):** impor rekap (M4), teks halaman (M5), klasifikasi (M6), field + Markdown final + `dprs.extraction/1` (M7), temuan (M8), konfirmasi berkas dan laporan (M9). Tabel §2.4 dibuat pada milestone masing-masing tanpa mengubah arti tabel inti M3. Ketersediaan data per milestone untuk DESKON: INTEGRATION.md.

## Keputusan yang menunggu user
- Q-25 (data dan fungsi yang sudah ada di DESKON: verifikasi klinis/koding, BAST/BAKB), Q-02 (spesifikasi laptop), Q-16 (lisensi bila didistribusikan)
- Q-19 (contoh struktur rekap e-Klaim TXT/XLSX sintetis, kolom tarif RS dan Top Up) — prasyarat M4; Q-20 (daftar dokumen wajib per jenis klaim) — prasyarat M8
- Q-35 (baru, untuk Tahap 1 M9): apakah ekspor laporan verifikasi membutuhkan kolom identitas seperti No. SEP. Sampai diputuskan, ekspor tidak memuat identitas pasien atau nama file sumber (ARCHITECTURE §6.2)
- Q-26 (cakupan FKTP/Apotek/Optik), Q-28 (aturan BAKB dan batas BA: hari kalender/kerja), Q-29 (cek "resume tanpa ICD" administratif atau medis), Q-30 (target performa dan akurasi), Q-33 (jumlah format faskes), Q-34 (keseragaman cetakan INA-CBG)
- Dijawab 2026-12-10: Q-27 (ADR-40), Q-31 (ADR-41)
- Asumsi A-01…A-10
- Lisensi PyMuPDF bila didistribusikan — Q-16

## Laporan Milestone 1 — Project Foundation (revisi DuckDB, 2026-12-09)

### Ringkasan implementasi
- **Backend** (`backend/`): FastAPI app factory dengan lifespan: layout data dir, bersihkan `temp/`, logging, buka DuckDB, migrasi otomatis (dengan backup), start `DatabaseWriter`. Saat berhenti: writer menghabiskan antrean, `CHECKPOINT`, file DB dilepas.
- **Database DuckDB 2.0.1** (menggantikan SQLite/SQLAlchemy/Alembic): `db/connection.py` (pengaturan, pesan jelas bila file terkunci/versi tidak cocok), `db/migrations.py` (migrasi SQL + checksum + backup otomatis), `db/writer.py` (penulis tunggal, commit berkelompok, task gagal tidak membatalkan task lain), `db/snapshot.py` (snapshot DuckDB/Parquet konsisten), `repositories/app_meta.py`, `migrations/0001_initial.sql`.
- **Konfigurasi:** `pydantic-settings` (prefix `DPRS_`), `DPRS_DB_MEMORY_LIMIT`, `DPRS_DB_THREADS` tervalidasi; host wajib loopback.
- **API:** `GET /api/v1/health` (database: versi DuckDB, versi skema, memory_limit, threads, writer; Tesseract), `GET /api/v1/system/info` (`instance_id` stabil), `POST /api/v1/system/snapshots`. Error RFC 9457. OpenAPI di `docs/openapi.json`.
- **CLI** (backend mati): `python -m app.cli info | snapshot | backup`. `python -m app` menolak start dengan pesan jelas bila DB sedang dipakai.
- **Standar integrasi:** UUIDv7, storage resolver (termasuk `backups/`, `snapshots/`).
- **Frontend:** status backend (info DuckDB) + tombol **Buat snapshot**; "Backend tidak terhubung" bila backend mati.
- **Skrip:** `dev.sh`, `check.sh`, `dev.ps1`, `stop.ps1` (hanya proses DPRS), `check.ps1` (W5, ringkasan PASS/FAIL), `lock-tests.ps1` (W5b).

### Hasil testing (Linux, Python 3.13.18, Node 22, Tesseract 5.3.4, DuckDB 2.0.1)
| Pemeriksaan | Hasil |
|---|---|
| pytest | **64 lulus**, dijalankan 3× berturut-turut tanpa flakiness |
| ruff, mypy `--strict` (app + tests) | lulus |
| OpenAPI sinkron, eslint, `tsc`, `next build` | lulus |
| Uji manual | health `ok`; instance kedua ditolak dengan pesan jelas; snapshot dari UI; `kill -9` backend lalu start ulang → data dan `instance_id` utuh; CLI `info` setelah backend berhenti |

Cakupan test database: pengaturan memory/threads/ekstensi; migrasi baru, idempoten, backup sebelum migrasi, rollback migrasi gagal, checksum, DB lebih baru dari kode, celah nomor migrasi; lock lintas proses (terbuka → ditolak, ditutup → bisa dibuka); 8 thread × 100 tulis pada baris yang sama tanpa konflik melalui writer; task gagal dalam kelompok; stop menghabiskan antrean; crash keras (`os._exit`) dengan transaksi belum di-commit; snapshot DuckDB dan Parquet saat aplikasi berjalan; CLI saat aplikasi berjalan dan mati.

**Hasil di Linux bukan bukti penerimaan di Windows.** Skrip `.ps1` dan perilaku DuckDB di Windows belum dijalankan oleh saya; lihat W1–W14.

### Kriteria penerimaan
| # | Kriteria | Status |
|---|---|---|
| 1 | Clone → README → jalan tanpa ubah kode | ✅ Linux dan Windows (W1–W14) |
| 2 | `/api/v1/health` 200 dengan status, versi, database, Tesseract | ✅ |
| 3 | Tanpa Tesseract → `degraded`, app tetap jalan | ✅ (test) |
| 4 | UI status; backend mati → "Backend tidak terhubung" | ✅ |
| 5 | Database di `DPRS_DATA_DIR`; migrasi idempoten | ✅ DuckDB (test) |
| 6 | Tanpa path absolut di kode; konfigurasi via `.env` | ✅ |
| 7 | Backend hanya listen di `127.0.0.1` | ✅ |
| 8 | pytest, lint, typecheck lulus | ✅ |
| 9 | `data/`, `.env`, `.venv`, `node_modules` tidak ter-commit | ✅ |
| 10 | PROJECT_STATUS diperbarui | ✅ |
| 11 | `instance_id` tetap setelah restart | ✅ (test + kill -9) |
| 12 | Error `application/problem+json` | ✅ |
| 13 | UUIDv7 & penolakan path traversal | ✅ |
| 14 | `docs/openapi.json` sinkron | ✅ |
| 15 | Tidak ada referensi ke DESKON di kode | ✅ |
| 16 | DuckDB dipatok tepat; memory/threads via env | ✅ |
| 17 | Satu jalur penulisan DB, worker tetap bisa paralel | ✅ writer + test 8 thread |
| 18 | Snapshot konsisten saat berjalan; akses langsung setelah berhenti | ✅ (test) |
| 19 | Backup otomatis sebelum migrasi + prosedur pemulihan terdokumentasi | ✅ (test + DATABASE.md) |

### Windows acceptance test (dijalankan user di laptop Windows)
Jalankan di PowerShell biasa (**bukan** "Run as administrator"), dari folder repo DPRS (folder yang berisi `backend`, `frontend`, `scripts`). Catat hasil tiap langkah.

Skrip yang dipakai hanya menyentuh proses DPRS: `dev.ps1` menghentikan proses yang ia jalankan sendiri, `stop.ps1` hanya menghentikan proses yang command line atau executable-nya berada di folder DPRS ini. Tidak ada skrip yang mematikan proses berdasarkan nama (`python`, `node`) atau sekadar berdasarkan port. Ketiga skrip (`check.ps1`, `lock-tests.ps1`, `stop.ps1`) juga dijalankan oleh CI di Windows PowerShell 5.1 pada `windows-latest`.

**Hasil di laptop Windows user** (dilaporkan user 2026-12-10, commit `f0036a8`; Windows 64-bit, Python 3.13.18, DuckDB 2.0.1, Node.js 24)
| Langkah | Hasil |
|---|---|
| W1–W4 (instalasi tanpa Administrator) | ✅ Prasyarat terbukti oleh W5 (uv, Node, dependensi backend/frontend terpasang); tidak dilaporkan terpisah |
| W5 `check.ps1` | ✅ PASS: 8/8 langkah, pytest 74 passed, lint/typecheck/build PASS, OpenAPI PASS |
| W5b `lock-tests.ps1` | ✅ PASS: 5/5 putaran, 4/4 test lock di setiap putaran |
| W6–W11 (start, UI, snapshot, lock saat berjalan, buka snapshot, stop, akses DB setelah berhenti, backup) | ✅ PASS |
| W12 (crash + recovery) | ✅ PASS setelah perbaikan `stop.ps1` (`9b4d1b0`); percobaan pertama gagal, lihat *Temuan W12* |
| W13 (memory/threads via `.env`) | ✅ PASS |
| W14 (isolasi: Tesseract, PATH, `markitdown-project` tidak berubah) | ✅ PASS |
| Pemeriksaan akhir | ✅ `check.ps1` ALL CHECKS PASSED; `lock-tests.ps1` 5/5 PASS; `app.cli info`: DuckDB 2.0.1, schema 1, Instance ID tetap; working tree bersih di `f0036a8` |

**A. Instalasi tanpa Administrator**
| # | Langkah | Hasil yang diharapkan |
|---|---|---|
| W1 | `uv --version`; `node --version`; `& "<path tesseract.exe>" --list-langs` | uv ada, Node ≥ 22, daftar bahasa memuat `eng` dan `ind`. Tidak ada prompt UAC |
| W2 | `git clone …`; `git checkout milestone-1-foundation`; `Copy-Item .env.example .env`; isi `DPRS_TESSERACT_CMD` dengan path Tesseract yang ada | `.env` berisi path dengan `/` |
| W3 | `cd backend; uv sync` | Python 3.13 dipakai/diunduh per-user; `duckdb==2.0.1` terpasang. Cek: `uv run python -c "import duckdb,sys; print(duckdb.__version__, sys.version)"` → `2.0.1 3.13.x` |
| W4 | `cd ..\frontend; npm install` | Selesai tanpa error dan tanpa UAC |
| W5 | Dari folder repo: `powershell -ExecutionPolicy Bypass -File scripts\check.ps1` | **PASS**: tabel *Ringkasan W5* berisi 8 baris `PASS` (ruff check, ruff format, mypy, pytest, openapi, lint, typecheck, build), lalu `ALL CHECKS PASSED`, exit 0. Di blok *short test summary info*, `SKIPPED` hanya boleh untuk test symlink (bila Windows tidak mengizinkan symlink tanpa Developer Mode). **FAIL**: ada baris `FAIL`, ada `FAILED`/`ERROR`, atau test lock/`test_windows_api_detects_holder…` berstatus `SKIPPED` |
| W5b | Dari folder repo: `powershell -ExecutionPolicy Bypass -File scripts\lock-tests.ps1` | Skrip menjalankan **tepat** 3 test lock (4 item, karena test pertama punya varian `ro` dan `rw`) sebanyak 5 putaran, dan menghitung item yang benar-benar dieksekusi dari laporan JUnit pytest. **PASS**: setiap putaran 4 baris `PASS`, diakhiri `W5b PASS: 5/5 putaran`, exit 0. **FAIL**: ada `FAIL` (gagal, skipped, atau jumlah item ≠ 4); skrip otomatis mencetak output pytest putaran itu dan hasil `diagnose_lock.py` (database sementara, bukan data DPRS) |

**B. Operasi database**
| # | Langkah | Hasil yang diharapkan |
|---|---|---|
| W6 | `scripts\dev.ps1`, buka http://127.0.0.1:3000 | Database: Normal, `DuckDB 2.0.1 · skema v1 · RAM maks ~954 MiB · 2 thread`; Tesseract: Normal. Catat **Instance ID** |
| W7 | Klik **Buat snapshot** | Muncul `data/snapshots/<id>/`; folder berisi `dprs-snapshot.duckdb` dan `manifest.json` |
| W8 | Saat DPRS masih jalan, di PowerShell lain: `cd backend; uv run python -m app.cli info` | Gagal dengan pesan "Database sedang dipakai proses lain" (kode keluar 2) |
| W9 | Saat DPRS masih jalan, buka snapshot: `uv run python -c "import duckdb; print(duckdb.connect(r'..\data\snapshots\<id>\dprs-snapshot.duckdb', read_only=True).sql('select * from app_meta'))"` | Menampilkan `instance_id` yang sama dengan W6 |

**C. Restart, recovery, akses setelah berhenti**
| # | Langkah | Hasil yang diharapkan |
|---|---|---|
| W10 | Ctrl+C di jendela dev; lalu `powershell -ExecutionPolicy Bypass -File scripts\stop.ps1` | Kedua proses berhenti; `stop.ps1` mencetak `Port 8000: bebas` dan `Port 3000: bebas`. `stop.ps1` hanya menghentikan proses yang berasal dari folder DPRS ini; program lain di port tersebut dilaporkan `BUKAN proses DPRS, tidak dihentikan` (exit 3) |
| W11 | Setelah berhenti: `cd backend; uv run python -m app.cli info`, lalu `uv run python -m app.cli backup` | `info` menampilkan duckdb 2.0.1, skema 1, instance_id sama; backup muncul di `data\backups\` |
| W12 | Simulasi crash: jalankan `dev.ps1`, lalu di PowerShell lain `powershell -ExecutionPolicy Bypass -File scripts\stop.ps1 -Ports 8000` (output memuat `milik DPRS [<pid>(python.exe) <- <pid>(python.exe)]`) (mematikan paksa **hanya** backend DPRS; jendela dev ikut berhenti karena backend hilang); jalankan `dev.ps1` lagi | DPRS start normal, Database Normal, **Instance ID sama** dengan W6 |
| W13 | Konfigurasi resource: set `DPRS_DB_MEMORY_LIMIT=512MB` dan `DPRS_DB_THREADS=1` di `.env`, jalankan ulang | UI menampilkan RAM maks ~488 MiB dan 1 thread |
| W14 | Isolasi: periksa bahwa `D:\MSSQL\markitdown-project` dan instalasi Tesseract tidak berubah, dan PATH tidak berubah (`$env:Path` sebelum/sesudah) | Tidak ada perubahan |

**Pemeriksaan akhir M1** (setelah W1–W14): jalankan berurutan, lalu kirim output-nya.
```powershell
git rev-parse --short HEAD                      # commit yang diuji
powershell -ExecutionPolicy Bypass -File scripts\check.ps1        # W5 ulang
powershell -ExecutionPolicy Bypass -File scripts\lock-tests.ps1   # W5b ulang
cd backend; uv run python -m app.cli info; cd ..                 # DPRS harus dalam keadaan berhenti
```
PASS bila: W1–W14 sesuai kolom hasil, `ALL CHECKS PASSED`, `W5b PASS: 5/5 putaran`, `app.cli info` menampilkan `duckdb_version : 2.0.1`, `schema_version : 1`, dan Instance ID yang sama dengan W6.

Bila satu langkah gagal, kirim seluruh output langkah itu dan output `uv run python -m app.cli info` (jika relevan).

### Perbaikan setelah W5 di Windows user (2026-12-10)
W5 user: 58 lulus, 3 gagal (`test_other_process_cannot_open_while_open_and_can_after_close`, `test_second_open_in_same_process_reports_lock_from_other_process`, `test_cli_when_stopped_and_when_running`).

**Akar masalah** (direproduksi di runner GitHub Actions `windows-latest`, `scripts/diagnose_lock.py`): DuckDB di Windows tidak memakai kata "lock". Pesannya `IO Error: Cannot open file "…": The process cannot access the file because it is being used by another process.` + `File is already open in <exe> (PID n)`. Bagian pertama berasal dari OS dan **mengikuti bahasa Windows**. Klasifikasi lama (`"lock" in message`) selalu gagal di Windows, sehingga error jatuh ke `DatabaseOpenError`. Di test pertama, exception itu tidak tertangkap oleh probe, sehingga stdout kosong. Proteksi single-instance sendiri **tetap bekerja** (proses kedua memang ditolak); yang salah hanya klasifikasi dan pesannya.

**Perbaikan** (`backend/app/db/connection.py`):
1. Mengenali penanda yang ditulis DuckDB sendiri (berbahasa Inggris, tidak dilokalkan): `Could not set lock on file` / `Conflicting lock is held` (Linux/macOS), `File is already open in` (Windows).
2. Di Windows, fallback yang tidak bergantung bahasa: `CreateFileW` pada file yang sama, lalu memeriksa error 32 (sharing violation) / 33 (lock violation). Diagnosis menunjukkan DuckDB membuka file dengan share mode 0, sehingga semua mode akses gagal dengan error 32 selama file dipegang.
3. Pesan lock menyebut proses pemegang, mis. `Dipegang oleh: C:\…\python.exe (PID 8952)`.
4. Error lain yang kebetulan memuat "lock" (mis. "block") tidak lagi salah diklasifikasi.

**Test** (tidak ada yang dihapus atau dijadikan skip): probe kini mencetak tipe dan pesan exception asli. Probe read-only **dan** read-write sama-sama ditolak saat backend berjalan dan berhasil setelah berhenti. Ditambahkan test PID pemegang, 5 siklus buka/tutup, file rusak ≠ lock, pesan Windows berbahasa Indonesia tanpa suffix DuckDB, serta cek Windows API (hanya berjalan di Windows; di Linux tercatat skipped). CI `backend-tests` menjalankan seluruh test di Windows dan Linux, lalu menjalankan test lock 10 kali.

**Hasil:** Linux 76 lulus, 1 skipped (test khusus Windows). `windows-latest` (Windows Server, UI bahasa Inggris, Python 3.13.17, DuckDB 2.0.1): semua test lulus dan test lock lulus 10 kali berturut-turut (commit `561abca`). **Validasi akhir tetap W5 di laptop user**, karena runner CI bukan laptop user dan bahasa Windows-nya berbeda.

### Temuan W12 di Windows user (2026-12-10)
**Gejala:** `stop.ps1 -Ports 8000` melaporkan backend DPRS sebagai "BUKAN proses DPRS". Proses yang listen di port 8000 (PID 20580) adalah `python.exe -m app` dari `%APPDATA%\uv\python\cpython-3.13-…\python.exe`; parent-nya (PID 14036) adalah `D:\MSSQL\DPRS\backend\.venv\Scripts\python.exe -m app`.

**Akar masalah:** di Windows, `.venv\Scripts\python.exe` adalah *launcher*. Launcher ini menjalankan interpreter dasar sebagai **proses anak**, dan anak itulah yang membuka port. Bila venv dibuat dari Python yang dikelola uv, executable dan command line proses anak tidak memuat path repo. `stop.ps1` lama hanya memeriksa proses pemilik port. Bug ini direproduksi di CI (`windows-uv-managed-python`): `stop.ps1` versi `5d478c9` gagal pada kasus 4 dan 5 dengan exit 3. Di CI sebelumnya bug tidak muncul karena venv dibuat dari Python `setup-python`, bukan Python terkelola uv.

**Perbaikan** (`scripts/stop.ps1`): proses pemilik port dianggap milik DPRS bila proses itu **atau leluhurnya** berjalan dari folder DPRS ini. Setiap langkah ke atas divalidasi:
- hanya `python`, `pythonw`, `uv`, `node` yang ditelusuri, maksimal 6 tingkat; PowerShell, cmd, dan explorer tidak pernah ditelusuri;
- parent harus dibuat **sebelum** child, sehingga PID parent yang sudah dipakai ulang oleh proses lain ditolak;
- proses DPRS teratas dihentikan beserta turunannya (`taskkill /T /F`).

Proses asing tetap dibiarkan (exit 3). Ditambahkan opsi `-WhatIf` untuk melihat apa yang akan dihentikan tanpa menghentikannya.

**Regression test** `scripts/tests/stop.tests.ps1` (6 kasus):
1. Python asing;
2. Python asing yang dijalankan Python asing;
3. Python asing dengan working directory di DPRS;
4. parent venv DPRS dengan child interpreter di luar repo;
5. backend asli `uv run python -m app`;
6. frontend `next dev`.

CI menjalankan test ini di `windows-latest` dengan Python biasa (6/6 PASS) dan dengan Python terkelola uv seperti di laptop user (kasus 1–5 PASS; versi lama gagal di kasus 4 dan 5). **W12 belum PASS sampai diuji ulang di laptop user.**

### Penyimpangan dari rencana
- Database diganti dari SQLite ke DuckDB atas keputusan user (ADR-04 direvisi).
- Health tidak menampilkan path data dir (ADR-25).
- Belum ada unit test frontend (lint, typecheck, build, dan uji browser saja). Diusulkan mulai M2.

### Pekerjaan berikutnya
- Milestone 2 — UI Skeleton di branch `milestone-2-ui-skeleton` dari `main` (keputusan K1–K4, 2026-12-10).

## Log pekerjaan
| Tanggal | Pekerjaan | File | Test |
|---|---|---|---|
| 2026-12-10 | Koreksi dokumentasi setelah review user atas PR #3: nama file pindah ke lokasi; pengajuan `closed`; kunci HMAC (pembuatan, akses, backup/restore, rotasi, kehilangan; HMAC bukan enkripsi); episode tanpa SEP tidak dideduplikasi otomatis, penggabungan lewat keputusan; istilah pengajuan vs berkas klaim; keputusan merujuk `run_id` dan temuan; riwayat penugasan vs keputusan; matriks privasi per kanal; batas fondasi M3; ketersediaan data per milestone di INTEGRATION. ADR-40…49 dan invarian tidak berubah | ARCHITECTURE, DATABASE, DOCUMENT_STANDARD, API, INTEGRATION, PROJECT_STATUS, references/ (PR #3) | – (dokumentasi) |
| 2026-12-10 | Keputusan arsitektur pemeriksaan klaim disetujui (Q-27, Q-31, F-01…F-05) dan dicatat sebagai ADR-40…49 + tujuh invarian; rancangan entitas; standar dokumen direvisi; roadmap sementara M3–M12; referensi OCR + referensi domain dibawa ke `main` | ARCHITECTURE, DATABASE, DOCUMENT_STANDARD, API, INTEGRATION, ENVIRONMENT, PROJECT_STATUS, references/ (PR dokumentasi) | – (dokumentasi) |
| 2026-12-10 | Windows acceptance M1 W1–W14 PASS di laptop user (`f0036a8`); M1 diterima; rencana M2 Tahap 1 disetujui (K1 basis `main`, K2 folder lokal, K3 `lucide-react`, K4 Vitest + Playwright proporsional) | PROJECT_STATUS | Hasil user |
| 2026-12-10 | Temuan W12: `stop.ps1` menelusuri leluhur proses tervalidasi (venv launcher + Python terkelola uv); regression test `scripts/tests/stop.tests.ps1`; job CI `windows-uv-managed-python` | `scripts/stop.ps1`, `scripts/tests/stop.tests.ps1`, workflow, PROJECT_STATUS | CI: 6/6 dan 5/5 PASS; versi lama terbukti gagal |
| 2026-12-10 | Persiapan acceptance Windows: `stop.ps1` hanya menghentikan proses DPRS; `check.ps1` dengan ringkasan PASS/FAIL; `lock-tests.ps1` (W5b); CI menjalankan ketiganya di Windows PowerShell 5.1 | `scripts/*.ps1`, workflow, PROJECT_STATUS, README | CI windows-latest |
| 2026-12-10 | Perbaikan deteksi lock DuckDB di Windows (temuan W5); CI Windows + Linux | `app/db/connection.py`, tests, `.github/workflows/backend-tests.yml`, `scripts/diagnose_lock.py` | 76 lulus (Linux), semua lulus (windows-latest) |
| 2026-12-10 | Referensi OCR diganti ke `convert.py` v4; ADR-11 diperbarui | `docs/references/OCR_REFERENCE_CONVERT_PY.md` (branch `docs/ocr-reference`), ARCHITECTURE, ENVIRONMENT | – |
| 2026-12-09 | SQLite diganti DuckDB 2.0.1: migrasi SQL, writer tunggal, snapshot, backup, CLI | backend/app/db, migrations, tests, docs | 64 test lulus |
| 2026-12-09 | Persyaratan lingkungan: tanpa Admin, Tesseract yang ada via `.env`, engine OCR via benchmark M4 | `ENVIRONMENT.md`, README, ARCHITECTURE | – |
| 2026-12-09 | Milestone 1 diimplementasikan dan diuji | backend/, frontend/, scripts/, docs/ | 40 test + lint/type/build lulus |
| 2026-12-09 | Rancangan + A-11 disetujui; referensi DESKON dicatat; M1 dimulai | docs | – |
| 2026-12-09 | Repo ditetapkan: github.com/glodyk/DPRS (masih kosong). Rancangan integration-ready DESKON: API v1, UUIDv7, standar metadata/Markdown, storage per document_id | `ARCHITECTURE.md`, `API.md`, `DOCUMENT_STANDARD.md`, `INTEGRATION.md`, `DATABASE.md`, `ANALISIS_AWAL.md` | – |
| 2026-12-09 | Keputusan: cek kelengkapan + rekap matching masuk ruang lingkup, setelah M5 | `PROJECT_STATUS.md`, `DATABASE.md` | – |
| 2026-12-09 | Analisis video demo (frame), evaluasi arsitektur, rancangan M1, risiko | `ANALISIS_AWAL.md`, `docs/*` | – |

## Berikutnya
Milestone 2 — UI Skeleton (review dan uji Windows). Setelah itu Tahap 1 M3 — Claim Submission & Document Input berdasarkan ADR-40…49.
