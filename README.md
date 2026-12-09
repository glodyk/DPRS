# DPRS — Document Processing & Review System

Aplikasi web lokal (single-user) untuk memproses dokumen PDF klaim BPJS Kesehatan: scan folder, ekstraksi teks (native/OCR Tesseract), konversi Markdown, review, dan rekap. Dirancang sebagai layanan mandiri yang nantinya dapat diintegrasikan dengan DESKON melalui API (lihat [docs/INTEGRATION.md](docs/INTEGRATION.md)).

> Status: **Milestone 1 — Project Foundation**. Lihat [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md).

## Prasyarat
| Komponen | Versi | Catatan |
|---|---|---|
| Python | 3.13+ | |
| [uv](https://docs.astral.sh/uv/) | 0.5+ | Manajer paket Python |
| Node.js | 22 LTS+ | Termasuk npm |
| Tesseract OCR | 5.x | Opsional di M1 (tanpa Tesseract status menjadi "Terbatas"). Wajib bahasa `ind` dan `eng`. |

Instal Tesseract:
- **Windows:** installer UB Mannheim (github.com/UB-Mannheim/tesseract/wiki), centang bahasa *Indonesian*. Jika tidak ada di PATH, isi `DPRS_TESSERACT_CMD` di `.env`.
- **Ubuntu/WSL2:** `sudo apt install tesseract-ocr tesseract-ocr-ind`

## Instalasi
```bash
git clone https://github.com/glodyk/DPRS.git
cd DPRS
cp .env.example .env              # opsional; default sudah berjalan tanpa .env

cd backend && uv sync && cd ..    # dependensi backend (membuat backend/.venv)
cd frontend && npm install && cd ..
```
Matikan telemetri Next.js (dilakukan otomatis oleh `npm run dev`/`build`, tetapi bisa dijalankan manual): `npx next telemetry disable`.

## Menjalankan
**Satu perintah:**
- Linux/WSL2/macOS: `bash scripts/dev.sh`
- Windows (PowerShell): `powershell -ExecutionPolicy Bypass -File scripts\dev.ps1`

**Manual (dua terminal):**
```bash
cd backend && uv run python -m app     # API  → http://127.0.0.1:8000/api/v1/docs
cd frontend && npm run dev             # UI   → http://127.0.0.1:3000
```
Database SQLite dan folder data dibuat otomatis di `data/` (atau `DPRS_DATA_DIR`) saat backend pertama kali berjalan; migrasi dijalankan otomatis.

## Pengujian
```bash
bash scripts/check.sh    # ruff, mypy, pytest, cek OpenAPI, eslint, tsc, next build
```
Atau per bagian: `cd backend && uv run pytest`, `cd frontend && npm run lint && npm run typecheck`.

Setelah mengubah API, perbarui kontrak: `cd backend && uv run python scripts/export_openapi.py`.

## Struktur
```
backend/    FastAPI (app/api, core, db, models, schemas, services, processors), migrasi Alembic, tests
frontend/   Next.js + TypeScript + Tailwind
docs/       Arsitektur, database, API, standar dokumen, integrasi, status, openapi.json
scripts/    dev.sh, dev.ps1, check.sh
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
