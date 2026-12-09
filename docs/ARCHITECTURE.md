# DPRS — Architecture

Status: v0.3 (disetujui 2026-12-09; M1 diimplementasikan). Repo: github.com/glodyk/DPRS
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
   │  /api/v1 → services/ → repositories/ → SQLite (WAL)   │ satu-satunya penulis DB
   │                                                    │
   └── JobManager ── ProcessPool (N worker adaptif) ────┘
                         │ processors/ (murni, tanpa DB)
                         ├─ pdf/      PyMuPDF: inspeksi, teks native, render halaman
                         ├─ ocr/      Tesseract CLI per halaman
                         └─ markdown/ normalisasi + generator
File system (DPRS_DATA_DIR): dprs.sqlite3, documents/<document_id>/, exports/, temp/, logs/
PDF sumber: dibaca langsung dari folder input (read-only)
```

## 3. Keputusan arsitektur (ADR)

| ID | Keputusan | Alasan | Status |
|---|---|---|---|
| ADR-01 | Aplikasi web lokal, backend bind `127.0.0.1` | Data medis tidak terekspos ke jaringan; tanpa server cloud | Ditetapkan user |
| ADR-02 | Frontend Next.js 16 + TypeScript strict + Tailwind, sebagai client-side SPA; rilis via `output: "export"` disajikan FastAPI | Semua logika di Python; satu proses saat rilis; telemetri dimatikan | Usulan (A-04) |
| ADR-03 | Backend FastAPI + Pydantic v2 | Typed, async, OpenAPI otomatis untuk review | Ditetapkan user |
| ADR-04 | SQLite (WAL, foreign_keys ON) via SQLAlchemy 2.0 + Alembic | Lokal, tanpa server; migrasi terdokumentasi | Usulan (A-05) |
| ADR-05 | Single-writer DB: worker tidak menyentuh DB | Mencegah `database is locked` | Usulan |
| ADR-06 | Job queue di SQLite + `ProcessPoolExecutor`; tanpa Celery/Redis | Single-user; dependensi minimal; status persisten untuk recovery | Usulan (A-06) |
| ADR-07 | Worker berbasis proses, jumlah adaptif (CPU, RAM via `psutil`), `OMP_THREAD_LIMIT=1` | PyMuPDF tidak thread-safe; OCR CPU-bound | Usulan |
| ADR-08 | Unit kerja = halaman; checkpoint per halaman | Recovery, PDF campuran scan/digital, review per halaman | Usulan |
| ADR-09 | Identitas file = SHA-256 konten + path relatif | Tidak memproses ulang file yang sama; deteksi perubahan | Usulan |
| ADR-10 | PDF sumber read-only, direferensikan dari lokasi asli | Tidak menggandakan GB data; tidak ada risiko kehilangan | Usulan (A-03) |
| ADR-11 | Engine OCR: **belum ditetapkan**. Kandidat PyMuPDF integrated OCR dan Tesseract CLI dibandingkan lewat benchmark di awal M4 (ENVIRONMENT.md §4). Bahasa `ind+eng`, DPI default 300 | Keputusan berbasis data di laptop user | Direvisi 2026-12-09 (sebelumnya: CLI) |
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
| ADR-25 | `/health` tidak menampilkan path absolut data dir (hanya di log startup) | Konsisten dengan aturan "path absolut tidak keluar dari API" | Diterapkan M1 (menyimpang dari draf §7 tugas 1.6) |

## 4. Alur pemrosesan
1. **Scan**: user memberi path folder input → backend menelusuri rekursif → setiap PDF dicatat (path relatif, ukuran, mtime, hash dihitung saat antre) → metadata RS dan jenis layanan dari nama folder (dengan tabel alias) → nomor SEP dari nama file bila cocok pola.
2. **Job**: user memilih dokumen → `jobs` + `job_items` dibuat (`queued`).
3. **Worker** (per dokumen, halaman demi halaman): buka PDF → per halaman cek text layer (jumlah karakter bermakna, rasio sampah, cakupan gambar) → native atau render grayscale + Tesseract → kirim hasil halaman ke proses utama.
4. **Proses utama** menyimpan hasil halaman (checkpoint) → setelah semua halaman: normalisasi → Markdown → validasi (jumlah halaman cocok, tidak kosong) → tulis atomik → status dokumen.
5. **Recovery**: saat startup, `job_items` `running` → `queued`; halaman yang sudah tersimpan dilewati.

## 5. Storage lokal
```
DPRS_DATA_DIR/                      (default ./data, di luar git)
├── dprs.sqlite3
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
| 2026-12-09 | ADR-11 direvisi (engine via benchmark), ADR-26 (lingkungan tanpa Admin) | Keputusan user |
| 2026-12-09 | ADR-23…25 dari implementasi M1 | Temuan saat implementasi |
| 2026-12-09 | ADR-16…22: integration-ready untuk DESKON, API v1, UUIDv7, storage per document_id | Arahan user tentang ekosistem DESKON |
