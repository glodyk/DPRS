# DPRS — Project Status

Terakhir diperbarui: 2026-12-09

## Status saat ini
**Fase: Milestone 1 — Project Foundation (sedang dikerjakan).** Rancangan disetujui 2026-12-09.

## Milestone
| # | Milestone | Status | Kriteria penerimaan |
|---|---|---|---|
| 0 | Analisis & rancangan | ✅ Disetujui | `ANALISIS_AWAL.md`, `ARCHITECTURE.md`, `DATABASE.md` disetujui |
| 1 | Project Foundation | 🟡 Dikerjakan | Lihat `ANALISIS_AWAL.md` §7 (10 kriteria) |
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

## Log pekerjaan
| Tanggal | Pekerjaan | File | Test |
|---|---|---|---|
| 2026-12-09 | Rancangan + A-11 disetujui; referensi DESKON dicatat; M1 dimulai | docs | – |
| 2026-12-09 | Repo ditetapkan: github.com/glodyk/DPRS (masih kosong). Rancangan integration-ready DESKON: API v1, UUIDv7, standar metadata/Markdown, storage per document_id | `ARCHITECTURE.md`, `API.md`, `DOCUMENT_STANDARD.md`, `INTEGRATION.md`, `DATABASE.md`, `ANALISIS_AWAL.md` | – |
| 2026-12-09 | Keputusan: cek kelengkapan + rekap matching masuk ruang lingkup, setelah M5 | `PROJECT_STATUS.md`, `DATABASE.md` | – |
| 2026-12-09 | Analisis video demo (frame), evaluasi arsitektur, rancangan M1, risiko | `ANALISIS_AWAL.md`, `docs/*` | – |

## Berikutnya
Setelah disetujui: Milestone 1 — Project Foundation.
