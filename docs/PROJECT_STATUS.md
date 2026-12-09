# DPRS — Project Status

Terakhir diperbarui: 2026-12-09

## Status saat ini
**Fase: Milestone 1 — Project Foundation selesai, menunggu review** (branch `milestone-1-foundation`). Rancangan disetujui 2026-12-09.

## Milestone
| # | Milestone | Status | Kriteria penerimaan |
|---|---|---|---|
| 0 | Analisis & rancangan | ✅ Disetujui | `ANALISIS_AWAL.md`, `ARCHITECTURE.md`, `DATABASE.md` disetujui |
| 1 | Project Foundation | 🟡 Selesai, menunggu review | Lihat `ANALISIS_AWAL.md` §7 (10 kriteria) |
| 2 | UI Skeleton | ⚪ | Semua halaman modul dapat dinavigasi, data dummy jelas ditandai |
| 3 | Input Manager | ⚪ | Scan folder rekursif, metadata RS/layanan/SEP, tanda "dicurigai", daftar sebelum proses |
| 4 | Processing Engine | ⚪ | Native/OCR per halaman, antrean, worker adaptif, retry, recovery setelah kill proses |
| 5 | Markdown Engine | ⚪ | Markdown per dokumen sesuai format, validasi |
| 5b | Document Classifier* | ⚪ | Klasifikasi halaman berbasis kata kunci, status lengkap/tidak lengkap |
| 6 | Document Review | ⚪ | PDF + Markdown berdampingan, navigasi halaman sinkron |
| 7 | Reporting | ⚪ | Export TXT, Excel, CSV, ringkasan |
| 8 | Rekap Matching* | ⚪ | Impor rekap, pencocokan SEP & field |
| 9 | Pengingat* | ⚪ | Teks pengingat per RS (kirim eksternal hanya jika disetujui) |

\* ditambahkan dari analisis video, disetujui user 2026-12-09 (dikerjakan setelah M5). Integrasi Telegram di M9 tetap menunggu persetujuan terpisah.

## Keputusan yang menunggu user
- Q-25 (data yang dibutuhkan DESKON), Q-02 (spesifikasi laptop), Q-16 (lisensi bila didistribusikan), Q-19/Q-20 (contoh rekap & daftar dokumen wajib)
- Asumsi A-01…A-10
- Lisensi PyMuPDF bila didistribusikan — Q-16

## Laporan Milestone 1 — Project Foundation (2026-12-09)

### Ringkasan implementasi
- **Backend** (`backend/`): FastAPI app factory dengan lifespan (buat layout data dir, bersihkan `temp/`, logging, migrasi Alembic otomatis, engine SQLite WAL). Konfigurasi `pydantic-settings` (prefix `DPRS_`, `.env` opsional, path relatif terhadap root repo, host wajib loopback). Error RFC 9457 untuk 404/405/422/500 dan error domain.
- **Standar integrasi:** `core/ids.py` (UUIDv7 RFC 9562, monoton, tanpa dependensi), `core/storage.py` (path resolver per `document_id`, penolakan path traversal termasuk via symlink, tulis atomik), `GET /api/v1/system/info` dengan `instance_id` yang dibuat sekali di migrasi pertama, OpenAPI diekspor ke `docs/openapi.json`.
- **Health:** `GET /api/v1/health` memeriksa database (`SELECT 1`) dan Tesseract (versi + bahasa; hasil di-cache 60 detik). Tesseract tidak ada atau bahasa kurang → `degraded`, aplikasi tetap jalan.
- **Database:** migrasi `0001_initial` membuat `app_meta` dan `settings`.
- **Frontend** (`frontend/`): Next.js 16.5 + React 19 + TypeScript strict + Tailwind 4. Halaman status backend (polling 5 detik) dengan klien API bertipe; tampilan khusus "Backend tidak terhubung". Font sistem (tanpa unduhan eksternal), telemetri dimatikan.
- **Script:** `scripts/dev.sh`, `scripts/dev.ps1`, `scripts/check.sh`.

### Hasil testing
| Pemeriksaan | Hasil |
|---|---|
| pytest (unit + integrasi) | **40 lulus**, 0 gagal |
| ruff check + format | lulus |
| mypy `--strict` (app + tests) | lulus, 39 file |
| OpenAPI `docs/openapi.json` sinkron | lulus |
| eslint | lulus |
| `tsc --noEmit` (setelah `next typegen`) | lulus |
| `next build` | lulus |
| Uji manual: `scripts/dev.sh` + curl + browser headless | health `ok` (Tesseract 5.3.4, `ind`+`eng`), system/info, 404 problem+json, CORS, UI normal dan UI saat backend mati (lihat `docs/screenshots/`) |

Lingkungan uji: Linux (Ubuntu 24.04), Python 3.13, Node 22, Tesseract 5.3.4. **Belum diuji di Windows** (`scripts/dev.ps1`).

### Kriteria penerimaan
| # | Kriteria | Status |
|---|---|---|
| 1 | Clone → README → jalan tanpa ubah kode | ✅ di Linux. ⚠️ Windows belum diuji |
| 2 | `/api/v1/health` 200 dengan status, versi, database, Tesseract | ✅ |
| 3 | Tanpa Tesseract → `degraded`, app tetap jalan | ✅ (test) |
| 4 | UI menampilkan status; backend mati → "Backend tidak terhubung" | ✅ (screenshot) |
| 5 | SQLite di `DPRS_DATA_DIR`; migrasi idempoten | ✅ (test) |
| 6 | Tanpa path absolut di kode; konfigurasi via `.env` | ✅ |
| 7 | Backend hanya listen di `127.0.0.1` | ✅ (validasi + test) |
| 8 | pytest, lint, typecheck lulus | ✅ |
| 9 | `data/`, `.env`, `.venv`, `node_modules` tidak ter-commit | ✅ |
| 10 | PROJECT_STATUS diperbarui | ✅ |
| 11 | system/info: `v1`, `dprs.document/1`, `instance_id` tetap setelah restart | ✅ (test) |
| 12 | Error `application/problem+json` | ✅ (test 404, 405) |
| 13 | UUIDv7: format, versi, urutan, unik 100.000; traversal ditolak | ✅ (test) |
| 14 | `docs/openapi.json` sinkron | ✅ (test) |
| 15 | Tidak ada referensi ke DESKON di kode | ✅ |

### Penyimpangan dari rencana
- Health tidak menampilkan path data dir (ADR-25); path dicetak di log startup.
- Tidak ada unit test frontend di M1 (cukup lint, typecheck, build, uji browser). Diusulkan menambah test komponen saat M2 ketika UI mulai bertambah.

### Revisi setelah review awal (2026-12-09)
- `scripts/dev.ps1` ditulis ulang: satu jendela, Ctrl+C menghentikan keduanya, pembersihan pohon proses dengan `taskkill /T /F`, cek prasyarat dan port, Next.js dijalankan via `node` (menghindari prompt "Terminate batch job").
- Ditambah `scripts/stop.ps1` (bebaskan port 8000/3000) dan `scripts/check.ps1` (semua pemeriksaan di Windows).
- README: panduan instalasi Windows langkah demi langkah dan troubleshooting.
- `backend/.python-version` = 3.13; `.gitattributes` (LF untuk `.sh`, CRLF untuk `.ps1`).
- `resolve_within` menolak path absolut gaya Windows (`C:/`, UNC) di semua OS; test symlink di-skip bila OS tidak mengizinkan symlink.
- `DOCUMENT_STANDARD.md` §1.3: aturan konsistensi SHA-256/UUIDv7, banyak lokasi, file berubah, file dipindah/dihapus.

### Windows acceptance test (dijalankan user)
| # | Langkah | Hasil yang diharapkan |
|---|---|---|
| W1 | Instalasi sesuai README bagian Windows, **tanpa Admin**, memakai Tesseract yang sudah ada via `DPRS_TESSERACT_CMD` di `.env` | `uv --version`, `node --version` berhasil; `<path tesseract> --list-langs` memuat `eng`, `ind`; PATH global dan project lama tidak berubah |
| W2 | `cd backend; uv sync` | Python 3.13 dipakai/diunduh otomatis, tanpa error |
| W3 | `scripts\check.ps1` | `ALL CHECKS PASSED` (test symlink boleh *skipped*) |
| W4 | `scripts\dev.ps1`, buka http://127.0.0.1:3000 | Status Normal untuk Database dan Tesseract |
| W5 | Ctrl+C di jendela dev | Kedua proses berhenti; `scripts\stop.ps1` melaporkan port 8000 dan 3000 bebas |
| W6 | Jalankan ulang `dev.ps1` | Instance ID sama dengan sebelumnya |
| W7 | Matikan hanya backend (tutup/stop) lalu muat ulang UI | "Backend tidak terhubung" |

**Belum diuji di Windows oleh saya**: lingkungan pengembangan saya Linux tanpa PowerShell, jadi skrip `.ps1` hanya ditinjau manual.

### Pekerjaan berikutnya
- Final review via PR; Windows acceptance test W1–W7.
- Milestone 2 — UI Skeleton (setelah review M1 dan Windows test lulus).

## Log pekerjaan
| Tanggal | Pekerjaan | File | Test |
|---|---|---|---|
| 2026-12-09 | Persyaratan lingkungan: tanpa Admin, Tesseract yang ada via `.env`, engine OCR via benchmark M4 | `ENVIRONMENT.md`, README, ARCHITECTURE | – |
| 2026-12-09 | Milestone 1 diimplementasikan dan diuji | backend/, frontend/, scripts/, docs/ | 40 test + lint/type/build lulus |
| 2026-12-09 | Rancangan + A-11 disetujui; referensi DESKON dicatat; M1 dimulai | docs | – |
| 2026-12-09 | Repo ditetapkan: github.com/glodyk/DPRS (masih kosong). Rancangan integration-ready DESKON: API v1, UUIDv7, standar metadata/Markdown, storage per document_id | `ARCHITECTURE.md`, `API.md`, `DOCUMENT_STANDARD.md`, `INTEGRATION.md`, `DATABASE.md`, `ANALISIS_AWAL.md` | – |
| 2026-12-09 | Keputusan: cek kelengkapan + rekap matching masuk ruang lingkup, setelah M5 | `PROJECT_STATUS.md`, `DATABASE.md` | – |
| 2026-12-09 | Analisis video demo (frame), evaluasi arsitektur, rancangan M1, risiko | `ANALISIS_AWAL.md`, `docs/*` | – |

## Berikutnya
Setelah disetujui: Milestone 1 — Project Foundation.
