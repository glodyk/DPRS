# DPRS — Architecture

Status: v0.4 (disetujui 2026-12-09; M1 diimplementasikan dengan DuckDB). Repo: github.com/glodyk/DPRS
Terakhir diperbarui: 2026-12-09

Dokumen ini mencatat keputusan arsitektur (ADR ringkas). Setiap perubahan arsitektur ditambahkan sebagai ADR baru dengan alasan; ADR lama tidak dihapus, hanya ditandai "digantikan oleh ADR-xx".

## 1. Konteks
DPRS adalah aplikasi web lokal single-user untuk memproses dokumen PDF klaim BPJS Kesehatan dari rumah sakit: scan folder, ekstraksi teks (native/OCR), konversi Markdown, review, dan rekap TXT/Excel. Referensi fungsional: aplikasi "SIPEKA Klaim" (lihat `ANALISIS_AWAL.md`). Tahap pertama tidak melakukan analisis medis atau keputusan kelayakan/pembayaran klaim.

## 2. Gambaran sistem

```
Browser DPRS (localhost:3000 dev / :8000 rilis)      DESKON (nanti, via API v1 yang sama)
   │  HTTP JSON + SSE (progres)
   ▼
FastAPI (127.0.0.1:8000) ── proses utama ───────────────┐
   │  /api/v1 ── baca (cursor) ──────────▶ DuckDB  dprs.duckdb   │
   │  tulis ──▶ DatabaseWriter (1 thread, antrean, commit kelompok)┘
   │
   └── JobManager ── ProcessPool (N worker OCR paralel) ── hasil ──▶ DatabaseWriter
                         │ processors/ (murni, tanpa DB)
                         ├─ pdf/      PyMuPDF: inspeksi, teks native, render halaman
                         ├─ ocr/      engine OCR (dipilih via benchmark M4)
                         └─ markdown/ normalisasi + generator
File system (DPRS_DATA_DIR): dprs.duckdb, documents/<document_id>/, backups/, snapshots/, exports/, temp/, logs/
PDF sumber: dibaca langsung dari folder input (read-only)
```

## 3. Keputusan arsitektur (ADR)

| ID | Keputusan | Alasan | Status |
|---|---|---|---|
| ADR-01 | Aplikasi web lokal, backend bind `127.0.0.1` | Data medis tidak terekspos ke jaringan; tanpa server cloud | Ditetapkan user |
| ADR-02 | Frontend Next.js 16 + TypeScript strict + Tailwind, sebagai client-side SPA; rilis via `output: "export"` disajikan FastAPI | Semua logika di Python; satu proses saat rilis; telemetri dimatikan | Usulan (A-04) |
| ADR-03 | Backend FastAPI + Pydantic v2 | Typed, async, OpenAPI otomatis untuk review | Ditetapkan user |
| ADR-04 | **DuckDB 2.0.1 (LTS) sebagai satu-satunya database**, file `dprs.duckdb`; akses via API Python DuckDB + repository bertipe (tanpa SQLAlchemy/Alembic) | Query/agregasi untuk rekap & analisis; familiar bagi user; lihat DUCKDB_EVALUATION.md | Direvisi 2026-12-09 (sebelumnya SQLite + SQLAlchemy/Alembic) |
| ADR-05 | **Satu thread penulis** (`DatabaseWriter`): semua tulis lewat antrean, dikomit berkelompok; worker OCR tetap paralel dan tidak menyentuh DB | DuckDB: konflik optimistik antar penulis, commit kecil mahal | Diterapkan M1 |
| ADR-06 | Job queue di database + `ProcessPoolExecutor`; tanpa Celery/Redis | Single-user; dependensi minimal; status persisten untuk recovery | Usulan (A-06) |
| ADR-07 | Worker berbasis proses, jumlah adaptif (CPU, RAM via `psutil`), `OMP_THREAD_LIMIT=1` | PyMuPDF tidak thread-safe; OCR CPU-bound | Usulan |
| ADR-08 | Unit kerja = halaman; checkpoint per halaman | Recovery, PDF campuran scan/digital, review per halaman | Usulan |
| ADR-09 | Identitas file = SHA-256 konten + path relatif | Tidak memproses ulang file yang sama; deteksi perubahan | Usulan |
| ADR-10 | PDF sumber read-only, direferensikan dari lokasi asli | Tidak menggandakan GB data; tidak ada risiko kehilangan | Usulan (A-03) |
| ADR-11 | Ekstraksi/OCR mengikuti referensi `convert.py` v4: native PyMuPDF lebih dulu, deteksi OCR per halaman (mode `auto/off/force`), OCR via PyMuPDF `get_textpage_ocr()` dengan folder `tessdata` yang sudah ada (diisi lewat `.env`, tanpa ubah PATH), `ind+eng`, DPI adaptif terhadap ukuran halaman (default 300, batas render 5000 px), sumber teks per halaman. OCR berjalan di proses worker dengan timeout per halaman. Tesseract CLI menjadi pembanding/fallback; parameter akhir ditetapkan lewat benchmark awal M4 (ENVIRONMENT.md §4). Detail: `docs/references/OCR_REFERENCE_CONVERT_PY.md` (branch `docs/ocr-reference`) | Tanpa Admin, tanpa PATH, memori terkendali; terbukti di skrip user | Direvisi 2026-12-10 (referensi convert.py v4). Asumsi: benchmark M4 tetap dijalankan |
| ADR-12 | Konfigurasi: default kode → `.env` → tabel `settings` (UI) | Tanpa path absolut; dapat diubah dari UI | Usulan |
| ADR-13 | Log tanpa isi teks dokumen/identitas pasien | Privasi data medis | Usulan |
| ADR-14 | Klasifikasi dokumen hanya berbasis aturan (folder, nama file, kata kunci); tanpa AI | Sesuai permintaan; deterministik dan dapat diaudit | Ditetapkan user |
| ADR-15 | `processors/pdf` diisolasi di balik antarmuka kecil | Memungkinkan ganti PyMuPDF (AGPL) ke pypdfium2 bila perlu distribusi | Usulan |
| ADR-16 | DPRS = layanan mandiri yang integration-ready untuk DESKON; repo, DB, storage terpisah; integrasi hanya via API | Isolasi eksperimen OCR; tanpa ketergantungan ke skema DESKON | Ditetapkan user |
| ADR-17 | API berversi `/api/v1`, error RFC 9457, OpenAPI diekspor ke `docs/openapi.json` | Kontrak stabil untuk DESKON; mudah direview | Usulan |
| ADR-18 | `document_id` = UUIDv7, dibuat sekali per konten (SHA-256) dan tidak pernah berubah | Standar terbuka, unik global, tanpa data pasien. Lihat DOCUMENT_STANDARD.md | Usulan (A-11) |
| ADR-19 | Standar metadata & Markdown berversi `dprs.document/1` | Kontrak data lintas sistem | Usulan |
| ADR-20 | Storage hasil dikunci per `document_id` (`data/documents/<document_id>/`), bukan per nama RS | Nama RS/folder bisa berubah; ID tidak. Akses dari luar hanya via API | Usulan |
| ADR-21 | `instance_id` (UUID) dibuat saat instalasi pertama, dilaporkan di `/system/info` | DESKON dapat membedakan beberapa instalasi DPRS | Usulan |
| ADR-22 | Auth, webhook, `external_ref` ditunda ke fase integrasi | Hindari kompleksitas sebelum diperlukan | Usulan |
| ADR-23 | Validasi konfigurasi menolak `DPRS_HOST` non-loopback | Mencegah data medis terekspos karena salah konfigurasi; dibuka ulang secara sadar di fase integrasi | Diterapkan M1 |
| ADR-24 | Frontend memakai font sistem (tanpa `next/font/google`); telemetri Next.js dimatikan di `predev`/`prebuild` | Build dan jalan offline, tanpa permintaan ke layanan eksternal | Diterapkan M1 |
| ADR-26 | Tanpa hak Administrator; memakai instalasi Tesseract yang ada via `.env`; tidak mengubah PATH global maupun project lama | Batasan laptop user (ENVIRONMENT.md) | Ditetapkan user |
| ADR-27 | Versi DuckDB dipatok tepat (`duckdb==2.0.1` + `uv.lock`); `memory_limit`/`threads` via env; ekstensi autoinstall/autoload dimatikan | Format file terikat versi; RAM untuk OCR; tanpa akses internet | Diterapkan M1 |
| ADR-28 | Migrasi SQL berurutan (`migrations/NNNN_*.sql`) dengan checksum, satu transaksi per migrasi, **backup otomatis** sebelum migrasi pada DB yang sudah berisi | DuckDB membatasi ALTER; migrasi dapat diaudit dan dipulihkan | Diterapkan M1 |
| ADR-30 | Frontend: route group `(app)` dengan satu AppShell; modul didefinisikan sekali di `config/navigation.ts`; `components/ui` (presentasional, tanpa API), `features/<modul>` (isi modul), `lib/api` (klien terpusat), logika berupa fungsi murni yang dites | Modular, mudah dikembangkan per milestone, tanpa duplikasi | Diterapkan M2 |
| ADR-31 | Status sistem dari satu `SystemStatusProvider` (polling `/health` 15 detik, pause saat tab tersembunyi); status tidak diketahui tidak pernah hijau; UI tidak menampilkan data atau proses fiktif (angka "—", empty state + milestone) | Status operasional harus jujur; beban backend kecil | Diterapkan M2 |
| ADR-32 | Ikon `lucide-react` (dibundel saat build); test frontend: Vitest untuk logika murni (di `check.ps1`), Playwright dengan API di-mock untuk smoke UI (CI) | Konsisten, offline; Playwright tidak dipasang di laptop user | Diterapkan M2 (keputusan user K3, K4) |
| ADR-29 | Snapshot konsisten (`POST /system/snapshots`, CLI saat aplikasi mati) ke file DuckDB atau Parquet | File DB terkunci selama DPRS berjalan | Diterapkan M1 |
| ADR-25 | `/health` tidak menampilkan path absolut data dir (hanya di log startup) | Konsisten dengan aturan "path absolut tidak keluar dari API" | Diterapkan M1 (menyimpang dari draf §7 tugas 1.6) |

## 4. Alur pemrosesan
1. **Scan**: user memberi path folder input → backend menelusuri rekursif → setiap PDF dicatat (path relatif, ukuran, mtime, hash dihitung saat antre) → metadata RS dan jenis layanan dari nama folder (dengan tabel alias) → nomor SEP dari nama file bila cocok pola.
2. **Job**: user memilih dokumen → `jobs` + `job_items` dibuat (`queued`).
3. **Worker** (per dokumen, halaman demi halaman): buka PDF → per halaman cek text layer (jumlah karakter bermakna, rasio sampah, cakupan gambar) → native atau render grayscale + Tesseract → kirim hasil halaman ke proses utama.
4. **Proses utama** menyimpan hasil halaman (checkpoint) → setelah semua halaman: normalisasi → Markdown → validasi (jumlah halaman cocok, tidak kosong) → tulis atomik → status dokumen.
5. **Recovery**: lihat §4.1.

### 4.1 Checkpoint & recovery (rancangan untuk M4, fondasinya di M1)
Tujuan: batch yang terputus (crash, laptop mati, aplikasi ditutup) **dilanjutkan tanpa mengulang dokumen dan halaman yang sudah selesai**.

**Sumber kebenaran berlapis**
1. **File halaman** `documents/<document_id>/pages/NNNN.txt` + `NNNN.json` (metode, alasan, confidence) ditulis atomik oleh proses utama segera setelah hasil diterima dari worker. Ini checkpoint utama, tahan crash tanpa menunggu commit DB.
2. **DuckDB** (`pages`, `job_items`, `jobs`) diperbarui lewat `DatabaseWriter` secara berkelompok (±1 detik atau per dokumen). Data yang sudah di-commit selamat dari crash karena WAL DuckDB direplay saat dibuka (diuji di M1).
3. **Markdown akhir** ditulis atomik hanya setelah semua halaman ada; status dokumen `done` di-commit setelah file Markdown ada.

**Status**
- `jobs.status`: `queued → running → (paused) → done | cancelled | interrupted`
- `job_items.status`: `queued → processing → done | partial | failed`, dengan `attempts` dan `last_error`
- `pages.status`: `done | failed`, dengan `method`, `reason`, `attempts`

**Saat startup (recovery)**
1. `jobs.running` → `interrupted`; `job_items.processing` → `queued`.
2. Untuk tiap item yang di-requeue: rekonsiliasi file halaman di disk dengan tabel `pages` (file ada tetapi baris belum di-commit → baris dibuat dari `NNNN.json`). Halaman yang lengkap **dilewati**.
3. Verifikasi SHA-256 sumber (DOCUMENT_STANDARD §1.3c). Bila berubah → `SOURCE_CHANGED`, tidak dilanjutkan.
4. User melihat job "terputus" di Processing Center dan memilih **Lanjutkan** (default) atau batalkan.
5. Dokumen `done` tidak pernah diproses ulang kecuali diminta (`force`) atau pengaturan ekstraksi berubah.

**Kegagalan**
- Halaman gagal (timeout/error OCR) → retry dengan batas (default 2), lalu `failed`; dokumen menjadi `partial`; batch berlanjut.
- Worker crash (segfault engine) → pool membuat worker baru; dokumen yang sedang diproses kembali ke antrean dengan `attempts+1`.
- Penulisan DB gagal → task writer gagal sendiri, tidak membatalkan task lain (diuji di M1).

**Kriteria penerimaan M4 (diusulkan):** kill paksa proses di tengah batch → restart → batch lanjut, halaman yang sudah selesai tidak diproses ulang (diverifikasi dengan hitungan pemrosesan per halaman), dan hasil akhir identik dengan batch yang tidak terputus.

## 5. Storage lokal
```
DPRS_DATA_DIR/                      (default ./data, di luar git)
├── dprs.duckdb                     database (terkunci selama DPRS berjalan)
├── backups/                        salinan otomatis sebelum migrasi + backup manual
├── snapshots/<id>/                 snapshot untuk analisis di luar DPRS
├── documents/<document_id>/
│   ├── document.md                 hasil akhir (DOCUMENT_STANDARD §3)
│   ├── meta.json                   metadata (DOCUMENT_STANDARD §2)
│   └── pages/0001.txt …            checkpoint per halaman
├── exports/                        TXT / XLSX / CSV
├── temp/                           dibersihkan saat startup
└── logs/
```
- Satu modul kecil `core/storage.py` adalah satu-satunya tempat yang menyusun path. Modul lain memanggil fungsi seperti `document_dir(document_id)`.
- Semua tulis bersifat atomik (file sementara lalu `os.replace`).
- PDF sumber tetap di folder asli (read-only). API menyajikannya via `GET /documents/{id}/file` setelah memverifikasi path berada di dalam `source` terdaftar.
- Sistem lain (DESKON) **tidak** membaca folder ini langsung, hanya lewat API. Format Markdown & metadata: lihat `DOCUMENT_STANDARD.md`.

## 6. Keamanan & privasi
- Bind `127.0.0.1`; CORS hanya origin frontend lokal.
- Tanpa API eksternal; `NEXT_TELEMETRY_DISABLED=1`.
- `data/` di luar version control; fixture test sintetis.
- File PDF disajikan hanya dari folder input yang terdaftar (cegah path traversal).

## 7. Riwayat perubahan
| Tanggal | Perubahan | Alasan |
|---|---|---|
| 2026-12-09 | Draf awal | Inisiasi proyek |
| 2026-12-09 | ADR-04/05 direvisi: DuckDB menggantikan SQLite; ADR-27…29 | Keputusan user setelah evaluasi DuckDB |
| 2026-12-10 | ADR-30…32: arsitektur frontend M2 | Rencana M2 Tahap 1 disetujui user |
| 2026-12-10 | ADR-11 direvisi: referensi OCR utama `convert.py` v4 (PyMuPDF `get_textpage_ocr`, tessdata via `.env`, DPI adaptif) | Koreksi referensi oleh user |
| 2026-12-09 | ADR-11 direvisi (engine via benchmark), ADR-26 (lingkungan tanpa Admin) | Keputusan user |
| 2026-12-09 | ADR-23…25 dari implementasi M1 | Temuan saat implementasi |
| 2026-12-09 | ADR-16…22: integration-ready untuk DESKON, API v1, UUIDv7, storage per document_id | Arahan user tentang ekosistem DESKON |
