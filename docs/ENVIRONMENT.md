# DPRS — Persyaratan Lingkungan Implementasi

Status: ditetapkan user 2026-12-09. Mengikat semua milestone.

## 1. Tanpa hak Administrator
DPRS harus dapat dipasang dan dijalankan oleh pengguna Windows **tanpa akses Administrator**.
- Python: dipasang per-user oleh `uv` (`uv python install 3.13` / otomatis saat `uv sync`), di folder profil pengguna.
- Dependensi Python: di `backend/.venv` (lokal proyek). Dependensi Node: di `frontend/node_modules`.
- Data runtime: di `DPRS_DATA_DIR` (default `data/` di folder proyek). Mulai M3.2 termasuk `keys/` (kunci audit, izin hanya untuk akun user; ARCHITECTURE §6.1). Tidak ada variabel `.env` baru di M3.2.
- Tidak ada service Windows, tidak ada registri, tidak ada port di bawah 1024, tidak ada aturan firewall (hanya `127.0.0.1`).

## 2. Tesseract: memakai instalasi yang sudah ada
Keputusan user:
1. **Memakai instalasi Tesseract yang sudah ada** di laptop. DPRS tidak menginstal ulang, memperbarui, atau mengubah instalasi tersebut (termasuk folder `tessdata`).
2. **Tidak mengubah Windows PATH global** dan tidak mengubah environment variable tingkat sistem/user. Lokasi Tesseract diberikan **lokal** lewat `.env` DPRS.
3. Bahasa OCR tetap **`ind+eng`** (`DPRS_OCR_LANG`).
4. Tidak memaksakan instalasi lewat winget atau installer lain. Panduan instalasi di README hanya untuk mesin yang **belum** memiliki Tesseract.

Konfigurasi di `.env` DPRS (contoh; sesuaikan dengan lokasi instalasi yang ada):
```dotenv
DPRS_TESSERACT_CMD=C:/Users/<nama>/AppData/Local/Tesseract-OCR/tesseract.exe
DPRS_OCR_LANG=ind+eng
# Disiapkan untuk M5 Extraction Engine (engine PyMuPDF butuh folder tessdata; belum dipakai di M1):
# DPRS_TESSDATA_DIR=C:/Users/<nama>/AppData/Local/Tesseract-OCR/tessdata
```
Aturan implementasi:
- Path dibaca dari konfigurasi, lalu diteruskan **langsung** ke subprocess atau ke PyMuPDF (`tessdata=`). DPRS tidak memodifikasi `os.environ["PATH"]` (berbeda dengan script lama). Jika `TESSDATA_PREFIX` diperlukan, ia diberikan hanya ke environment subprocess yang dipanggil, bukan ke proses DPRS atau sistem.
- Jika `DPRS_TESSERACT_CMD` tidak diisi, DPRS boleh *mencari* (read-only) di lokasi umum: PATH, `%LOCALAPPDATA%\Tesseract-OCR`, `C:\Program Files\Tesseract-OCR`, `C:\Program Files (x86)\Tesseract-OCR`. Hasil pencarian ditampilkan di health check, tanpa ditulis ke mana pun. (Diimplementasikan saat M5; di M1 isi `DPRS_TESSERACT_CMD`.)
- Health check memverifikasi versi dan bahasa `ind`/`eng` secara read-only (`--version`, `--list-langs`).

## 3. Isolasi dari project lama
- `D:\MSSQL\markitdown-project` (berisi `convert.py`) **tidak disentuh**: tidak dibaca saat runtime, tidak dibagi venv/dependensi, tidak diubah.
- DPRS memiliki environment Python sendiri (`backend/.venv` via `uv`). Tidak memakai `pip install` global.
- `convert.py` hanya menjadi referensi desain (`docs/references/OCR_REFERENCE_CONVERT_PY.md`).

## 4. Engine OCR: benchmark di awal M5 (Extraction Engine)
Acuan (ADR-11, referensi `convert.py` v4): PyMuPDF `get_textpage_ocr()` dengan folder `tessdata` yang sudah ada. Benchmark menetapkan parameter (DPI, batas render, jumlah worker) dan membandingkannya dengan Tesseract CLI sebagai fallback. Kedua kandidat diuji pada sampel dan mesin yang sama (laptop user):

| Kandidat | Butuh |
|---|---|
| A. PyMuPDF integrated OCR (`page.get_textpage_ocr(tessdata=…)`), seperti `convert.py` v4 (acuan) | Hanya folder `tessdata` yang sudah ada (direncanakan `DPRS_TESSDATA_DIR`); `tesseract.exe` dan PATH tidak diperlukan |
| B. Tesseract CLI (subprocess), memakai `tesseract.exe` yang sudah ada | Executable + `tessdata` yang sudah ada |

Aspek perbandingan (ditetapkan user) dan cara ukur:
| Aspek | Ukuran |
|---|---|
| Kualitas OCR | CER/WER terhadap teks acuan pada halaman sampel berlabel; ketepatan field kunci (No. SEP, No. RM, tanggal, nominal) |
| Penggunaan RAM | Puncak RSS per worker (psutil) per halaman dan per dokumen, termasuk efek DPI adaptif (batas render 5000 px, direncanakan `DPRS_OCR_MAX_RENDER_PX`) |
| Kecepatan | Detik per halaman (median, p95) pada 300 DPI; throughput dengan 1 dan N worker |
| Stabilitas batch | Batch ≥ 500 halaman tanpa crash/kebocoran memori; perilaku pada PDF rusak |
| Timeout & recovery | Kemampuan menghentikan halaman macet; dampak crash engine terhadap worker dan batch |
| Instalasi tanpa Admin | Langkah yang dibutuhkan di laptop user dengan instalasi Tesseract yang ada |

Hasil: ADR baru yang menetapkan **engine utama** dan, bila perlu, **fallback** (mis. A untuk normal, B untuk timeout/isolasi, atau sebaliknya). Arsitektur processor dibuat agar engine dapat dipilih lewat konfigurasi (`DPRS_OCR_ENGINE`).

## 5. Versi minimum
| Komponen | Versi | Sumber kebenaran |
|---|---|---|
| Python | ≥ 3.13 | `backend/pyproject.toml` (`requires-python`), `backend/.python-version` |
| Node.js | ≥ 22 LTS | README |
| Tesseract | 5.x (yang sudah terpasang) | Health check melaporkan versi |
| DuckDB | **tepat 2.0.1** (LTS) | `backend/pyproject.toml` + `backend/uv.lock`; dipasang ke `.venv` DPRS tanpa Admin (wheel `abi3 win_amd64`) |
| tzdata | ≥ 2025.2 (M3.2) | `backend/pyproject.toml` + `backend/uv.lock`; paket Python murni di `.venv`. Wajib di Windows: Windows tidak punya basis data zona waktu IANA, sehingga tanpa paket ini DuckDB tidak dapat mengembalikan nilai `TIMESTAMPTZ` ke Python (ditemukan CI `windows-latest`). Tidak mengubah zona waktu sistem |
