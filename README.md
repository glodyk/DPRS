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
| Tesseract OCR | 5.x, bahasa `ind` dan `eng` | Belum dipakai untuk OCR di M1, tetapi diperiksa oleh health check. Tanpa Tesseract status menjadi "Terbatas" (`degraded`). |

## Instalasi di Windows 10/11

Semua perintah dijalankan di **PowerShell** (bukan Command Prompt). `winget` sudah tersedia di Windows 10/11 terbaru. Setelah setiap instalasi, **tutup lalu buka ulang PowerShell** agar PATH diperbarui.

### 1. Git, Node.js, uv
```powershell
winget install --id Git.Git -e
winget install --id OpenJS.NodeJS.LTS -e
winget install --id astral-sh.uv -e
```
Alternatif uv tanpa winget: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`

### 2. Python 3.13
Tidak perlu instal manual. `uv` membaca `backend/.python-version` dan mengunduh Python 3.13 saat `uv sync`. Untuk memasang sendiri: `uv python install 3.13`.

### 3. Tesseract OCR + bahasa `ind` dan `eng`
```powershell
winget install --id UB-Mannheim.TesseractOCR -e
```
Atau unduh installer dari https://github.com/UB-Mannheim/tesseract/wiki. Saat instalasi, buka **Additional language data (download)** dan centang **Indonesian**. Bahasa English sudah termasuk secara default.

Tesseract biasanya terpasang di `C:\Program Files\Tesseract-OCR` dan **tidak otomatis masuk PATH**. Pilih salah satu:
- Tambahkan folder tersebut ke PATH (Settings → System → About → Advanced system settings → Environment Variables → Path → Edit → New), atau
- Isi di file `.env` DPRS: `DPRS_TESSERACT_CMD=C:/Program Files/Tesseract-OCR/tesseract.exe` (gunakan garis miring `/`).

Verifikasi:
```powershell
& "C:\Program Files\Tesseract-OCR\tesseract.exe" --list-langs   # harus memuat: eng, ind
```
Jika `ind` belum ada, unduh `ind.traineddata` dari https://github.com/tesseract-ocr/tessdata dan salin ke `C:\Program Files\Tesseract-OCR\tessdata\` (butuh hak administrator).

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
- Jika jendela ditutup paksa dan port 8000/3000 masih terpakai: `powershell -ExecutionPolicy Bypass -File scripts\stop.ps1`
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
Database SQLite dan folder data dibuat otomatis di `data/` (atau `DPRS_DATA_DIR`) saat backend pertama kali berjalan; migrasi dijalankan otomatis. Telemetri Next.js dimatikan otomatis oleh `npm run dev`/`build`.

Setelah mengubah API, perbarui kontrak: `cd backend && uv run python scripts/export_openapi.py`.

## Troubleshooting
| Gejala | Penyebab & solusi |
|---|---|
| `running scripts is disabled on this system` | Jalankan dengan `powershell -ExecutionPolicy Bypass -File ...` seperti di atas |
| `'uv' tidak ditemukan` / `'node' tidak ditemukan` | Buka ulang PowerShell setelah instalasi; cek `uv --version`, `node --version` |
| UI: "Backend tidak terhubung" | Backend belum jalan atau port berbeda; cek log di jendela dev |
| Status Tesseract "Terbatas" | Tesseract tidak ada di PATH / bahasa `ind` belum ada. Atur `DPRS_TESSERACT_CMD` dan cek `--list-langs` |
| `port 8000 sudah dipakai` | Jalankan `scripts\stop.ps1` |
| `DPRS_HOST must be a loopback address` | Disengaja: DPRS hanya boleh listen di `127.0.0.1` |

## Struktur
```
backend/    FastAPI (app/api, core, db, models, schemas, services, processors), migrasi Alembic, tests
frontend/   Next.js + TypeScript + Tailwind
docs/       Arsitektur, database, API, standar dokumen, integrasi, status, openapi.json
scripts/    dev.sh, check.sh (Linux/macOS); dev.ps1, stop.ps1, check.ps1 (Windows)
data/       Runtime (diabaikan git)
```

## Dokumentasi
- [Analisis awal & rencana](docs/ANALISIS_AWAL.md)
- [Arsitektur (ADR)](docs/ARCHITECTURE.md)
- [Database](docs/DATABASE.md)
- [API](docs/API.md) · [openapi.json](docs/openapi.json)
- [Standar dokumen: document_id, metadata, Markdown](docs/DOCUMENT_STANDARD.md)
- [Strategi integrasi DESKON](docs/INTEGRATION.md)

## Privasi
Semua pemrosesan berjalan lokal, tanpa layanan eksternal. Backend menolak alamat bind selain loopback. Folder `data/` dan `.env` tidak pernah di-commit. Log tidak berisi isi dokumen.
