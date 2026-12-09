# DPRS — Document Processing & Review System

Aplikasi web lokal (single-user) untuk memproses dokumen PDF klaim BPJS Kesehatan: scan folder, ekstraksi teks (native/OCR Tesseract), konversi Markdown, review, dan rekap.

> Status: **Milestone 1 — Project Foundation** (sedang dikerjakan). Lihat [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md).

## Dokumentasi
- [Analisis awal & rencana](docs/ANALISIS_AWAL.md)
- [Arsitektur (ADR)](docs/ARCHITECTURE.md)
- [Database](docs/DATABASE.md)
- [API](docs/API.md)
- [Standar dokumen: document_id, metadata, Markdown](docs/DOCUMENT_STANDARD.md)
- [Strategi integrasi DESKON](docs/INTEGRATION.md)

## Privasi
Semua pemrosesan berjalan lokal. Backend hanya listen di `127.0.0.1`. Folder `data/` tidak pernah di-commit.
