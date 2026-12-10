# DPRS — Document Processing & Review System

Aplikasi web lokal (single-user) untuk memproses dokumen PDF klaim BPJS Kesehatan: scan folder, ekstraksi teks (native/OCR Tesseract), konversi Markdown, review, dan rekap. Dirancang sebagai layanan mandiri yang nantinya dapat diintegrasikan dengan DESKON melalui API (lihat [docs/INTEGRATION.md](docs/INTEGRATION.md)).

> Status: **Milestone 1 — Project Foundation**. Lihat [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md).

## Prasyarat
| Komponen | Versi | Catatan |
|---|---|---|
| Python | **3.13 atau lebih baru** (wajib) | Ditetapkan di `backend/pyproject.toml` (`requires-python = ">=3.13"`) dan `backend/.python-version`. `uv` otomatis mengunduh Python 3.13 bila belum ada. |
| uv | 0.5+ | Manajer paket & environment Python |
| Node.js | 22 LTS atau lebih baru | Termasuk npm |
| Git | terbaru | |
| Tesseract OCR | 5.x yang **sudah terpasang**, bahasa `ind` dan `eng` | Diarahkan lewat `.env` (`DPRS_TESSERACT_CMD`), tanpa mengubah PATH. Belum dipakai untuk OCR di M1, tetapi diperiksa oleh health check. Tanpa Tesseract status menjadi "Terbatas" (`degraded`). |

## Instalasi di Windows 10/11

Semua perintah dijalankan di **PowerShell** (bukan Command Prompt). `winget` sudah tersedia di Windows 10/11 terbaru. Setelah setiap instalasi, **tutup lalu buka ulang PowerShell** agar PATH diperbarui.

### 1. Git, Node.js, uv
```powershell
winget install --id Git.Git -e
winget install --id OpenJS.NodeJS.LTS -e
winget install --id astral-sh.uv -e
```
Lewati yang sudah terpasang. **Tanpa hak Administrator:** uv dapat dipasang per-user dengan `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`. Bila installer Node.js meminta Administrator, gunakan arsip ZIP Node.js (nodejs.org → Windows Binary .zip) yang diekstrak ke folder profil Anda dan ditambahkan ke PATH **user** atau dijalankan dari sesi PowerShell tersebut.

### 2. Python 3.13
Tidak perlu instal manual. `uv` membaca `backend/.python-version` dan mengunduh Python 3.13 saat `uv sync`. Untuk memasang sendiri: `uv python install 3.13`.

### 3. Tesseract OCR (memakai instalasi yang sudah ada)
DPRS **tidak perlu hak Administrator** dan **tidak mengubah** instalasi Tesseract maupun Windows PATH. Lihat [docs/ENVIRONMENT.md](docs/ENVIRONMENT.md).

**Sudah punya Tesseract** (mis. dipakai script lain): cukup arahkan DPRS ke executable tersebut lewat file `.env` di folder DPRS (dibuat pada langkah 4):
```dotenv
DPRS_TESSERACT_CMD=C:/Users/<nama>/AppData/Local/Tesseract-OCR/tesseract.exe
DPRS_OCR_LANG=ind+eng
```
Gunakan garis miring `/`. Lokasi umum: `%LOCALAPPDATA%\Tesseract-OCR` (instalasi per-user) atau `C:\Program Files\Tesseract-OCR`. Cek lokasinya tanpa mengubah apa pun:
```powershell
Test-Path "$env:LOCALAPPDATA\Tesseract-OCR\tesseract.exe"
& "$env:LOCALAPPDATA\Tesseract-OCR\tesseract.exe" --list-langs   # harus memuat: eng, ind
```

**Belum punya Tesseract** (mesin baru saja): pasang dari https://github.com/UB-Mannheim/tesseract/wiki (pilih instalasi per-user bila tidak punya hak Administrator, dan centang bahasa *Indonesian*), lalu isi `.env` seperti di atas.

### 4. Ambil kode dan pasang dependensi
```powershell
git clone https://github.com/glodyk/DPRS.git
cd DPRS
Copy-Item .env.example .env        # opsional; edit DPRS_TESSERACT_CMD bila perlu
cd backend;  uv sync;     cd ..
cd frontend; npm install; cd ..
```

### 5. Menjalankan (Windows)
```powershell
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
```
- Backend dan frontend berjalan **di jendela yang sama**; log keduanya tampil di sana.
- Buka http://127.0.0.1:3000 (UI) dan http://127.0.0.1:8000/api/v1/docs (API).
- **Menghentikan:** tekan **Ctrl+C sekali** di jendela tersebut. Script menghentikan seluruh pohon proses (uv → python, node → worker Next.js).
- Jika jendela ditutup paksa dan port 8000/3000 masih terpakai: `powershell -ExecutionPolicy Bypass -File scripts\stop.ps1`. Skrip ini hanya menghentikan proses yang berasal dari folder DPRS ini (termasuk interpreter Python yang dijalankan oleh `.venv`); program lain di port tersebut dibiarkan dan dilaporkan. Tambahkan `-WhatIf` untuk melihat apa yang akan dihentikan tanpa menghentikannya.
- Bila Windows Firewall bertanya, akses tidak diperlukan karena aplikasi hanya mendengarkan `127.0.0.1`. Pilih *Cancel*.

### 6. Menjalankan seluruh pemeriksaan (Windows)
```powershell
powershell -ExecutionPolicy Bypass -File scripts\check.ps1
```
Menjalankan ruff, mypy, pytest, cek OpenAPI, eslint, tsc, dan `next build`. Berakhir dengan `ALL CHECKS PASSED` atau berhenti di langkah yang gagal.

Catatan: satu test symlink otomatis di-*skip* di Windows tanpa Developer Mode. Ini normal.

## Instalasi di Linux / WSL2 / macOS
```bash
# Ubuntu/WSL2: Tesseract + bahasa
sudo apt install tesseract-ocr tesseract-ocr-ind
# uv
curl -LsSf https://astral.sh/uv/install.sh | sh
# Node.js 22 LTS: via nvm atau paket distribusi

git clone https://github.com/glodyk/DPRS.git && cd DPRS
cp .env.example .env                      # opsional
(cd backend && uv sync) && (cd frontend && npm install)

bash scripts/dev.sh                       # Ctrl+C menghentikan keduanya
bash scripts/check.sh                     # seluruh pemeriksaan
```

## Menjalankan manual (semua OS, dua terminal)
```bash
cd backend && uv run python -m app     # API  → http://127.0.0.1:8000/api/v1/docs
cd frontend && npm run dev             # UI   → http://127.0.0.1:3000
```
Database DuckDB (`data/dprs.duckdb`) dan folder data dibuat otomatis di `data/` (atau `DPRS_DATA_DIR`) saat backend pertama kali berjalan; migrasi dijalankan otomatis (dengan backup otomatis bila sudah ada data). Telemetri Next.js dimatikan otomatis oleh `npm run dev`/`build`.

Setelah mengubah API, perbarui kontrak: `cd backend && uv run python scripts/export_openapi.py`.

## Database (DuckDB)
- Versi DuckDB dipatok (`duckdb==2.0.1`) dan dipasang ke `backend/.venv` oleh `uv sync`; tidak memakai/mengubah DuckDB lain di laptop.
- Batas sumber daya di `.env`: `DPRS_DB_MEMORY_LIMIT` (default `1GB`), `DPRS_DB_THREADS` (default `2`).
- **Selama DPRS berjalan, `data/dprs.duckdb` terkunci** dan tidak bisa dibuka tool lain. Untuk analisis: tombol **Buat snapshot** di UI (hasil di `data/snapshots/`), atau hentikan DPRS lalu buka file langsung.
- Perintah saat backend **mati** (dari folder `backend`):
  ```
  uv run python -m app.cli info                       # versi DuckDB, versi skema, instance_id
  uv run python -m app.cli snapshot [--format parquet]
  uv run python -m app.cli backup
  ```
- Detail, prosedur upgrade, dan pemulihan: [docs/DATABASE.md](docs/DATABASE.md).

## Troubleshooting
| Gejala | Penyebab & solusi |
|---|---|
| `running scripts is disabled on this system` | Jalankan dengan `powershell -ExecutionPolicy Bypass -File ...` seperti di atas |
| `'uv' tidak ditemukan` / `'node' tidak ditemukan` | Buka ulang PowerShell setelah instalasi; cek `uv --version`, `node --version` |
| UI: "Backend tidak terhubung" | Backend belum jalan atau port berbeda; cek log di jendela dev |
| Status Tesseract "Terbatas" | `DPRS_TESSERACT_CMD` belum diisi/salah, atau bahasa `ind` tidak ada di `tessdata`. Periksa path di `.env` dan `--list-langs`. Jangan ubah PATH global. |
| `port 8000 sudah dipakai` | Jalankan `scripts\stop.ps1`. Jika dilaporkan `BUKAN proses DPRS`, tutup program itu sendiri |
| `DPRS_HOST must be a loopback address` | Disengaja: DPRS hanya boleh listen di `127.0.0.1` |
| `Database sedang dipakai proses lain` | DPRS lain masih berjalan, atau file dibuka DuckDB CLI/DBeaver. Tutup proses tersebut; jalankan `scripts\\stop.ps1` |
| Database tidak dapat dibuka setelah memakai DuckDB versi lain | Pulihkan dari `data/backups/` (lihat docs/DATABASE.md) |

## Struktur
```
backend/    FastAPI (app/api, core, db, repositories, schemas, services, processors), migrations/*.sql, tests
frontend/   Next.js + TypeScript + Tailwind: src/app/(app) (7 modul), components/{layout,ui}, features/<modul>, config/navigation.ts, lib/api; e2e/ (Playwright)
docs/       Arsitektur, database, API, standar dokumen, integrasi, status, openapi.json
scripts/    dev.sh, check.sh (Linux/macOS); dev.ps1, stop.ps1, check.ps1, lock-tests.ps1 (Windows)
data/       Runtime (diabaikan git)
```

## Dokumentasi
- [Analisis awal & rencana](docs/ANALISIS_AWAL.md)
- [Arsitektur (ADR)](docs/ARCHITECTURE.md)
- [Database (DuckDB)](docs/DATABASE.md) · [Evaluasi DuckDB](docs/DUCKDB_EVALUATION.md)
- [API](docs/API.md) · [openapi.json](docs/openapi.json)
- [Standar dokumen: document_id, metadata, Markdown](docs/DOCUMENT_STANDARD.md)
- [Strategi integrasi DESKON](docs/INTEGRATION.md)
- [Persyaratan lingkungan (tanpa Admin, Tesseract yang ada)](docs/ENVIRONMENT.md)

## Privasi
Semua pemrosesan berjalan lokal, tanpa layanan eksternal. Backend menolak alamat bind selain loopback. Folder `data/` dan `.env` tidak pernah di-commit. Log tidak berisi isi dokumen.
