# Referensi Teknis OCR: `convert.py` (versi 4)

Status: referensi untuk Milestone 4 (Processing Engine) dan 5 (Markdown Engine). **Bukan kode DPRS** dan tidak disalin ke repositori.
Sumber: `convert.py` versi 4 milik user (372 baris, diunggah 2026-12-10), **menggantikan** versi 3 (278 baris) yang dianalisis 2026-12-09. `D:\MSSQL\markitdown-project` tidak disentuh.

## 1. Ringkasan script versi 4
CLI lokal: satu berkas atau folder masuk, Markdown (+ JSON) keluar.

| Aspek | Perilaku versi 4 |
|---|---|
| Ekstraksi PDF | PyMuPDF untuk **semua** PDF. Native lebih dulu: `page.get_text("words")`, lalu disusun ulang menjadi baris oleh `words_to_lines()` |
| Tata letak | `words_to_lines()`: kata dikelompokkan per baris menurut titik tengah vertikal; celah horizontal > 1,2× tinggi baris menjadi 3 spasi (kolom tabel/formulir tetap terbaca). Dipakai untuk teks native **dan** hasil OCR |
| Deteksi OCR per halaman | `page_needs_ocr()`: (1) karakter non-spasi < `--min-text-chars` (30); (2) > 10% karakter rusak (`U+FFFD` atau private-use `U+E000–U+F8FF`); (3) satu gambar menutupi > 60% halaman **dan** teks native < 300 karakter (scan dengan sedikit teks digital: kop, cap, nomor halaman) |
| Mode OCR | `auto` (default), `off`, `force`. Gambar selalu OCR; `off` pada gambar ditolak |
| Mesin OCR | `page.get_textpage_ocr(language="ind+eng", dpi=…, full=True, tessdata=<folder>)`: Tesseract yang tertanam di PyMuPDF, hanya butuh folder `tessdata` |
| Lokasi tessdata | `find_tessdata()`: `TESSDATA_PREFIX` → folder di samping `TESSERACT_CMD`/`tesseract` di PATH → `%LOCALAPPDATA%\Tesseract-OCR`, `%LOCALAPPDATA%\Programs\Tesseract-OCR` → `Program Files` → lokasi Linux/macOS. Folder dianggap sah bila berisi `*.traineddata`. **PATH tidak diubah** |
| Validasi bahasa | `check_languages()` memeriksa `ind.traineddata` dan `eng.traineddata`; dicari hanya saat OCR benar-benar dibutuhkan |
| DPI adaptif | `dpi = max(72, min(--ocr-dpi, 5000 px / sisi terpanjang halaman dalam inci))`. Halaman A4 tetap 300 DPI; halaman besar (A3, gambar resolusi tinggi) diturunkan agar render tidak melebihi 5000 px |
| Rotasi | `page.remove_rotation()` sebelum ekstraksi |
| Input | PDF, gambar (`png/jpg/tif/bmp`, dikonversi ke PDF lalu di-OCR), dan format lain (`docx/xlsx/html/…`) lewat MarkItDown |
| Pemeriksaan | PDF terkunci password dan PDF tanpa halaman ditolak; dokumen tanpa teks sama sekali dianggap gagal |
| Output | Per halaman `<!-- Halaman n \| Sumber: teks asli/OCR -->`, dipisah `---`; teks halaman di dalam blok kode `text` agar kolom terjaga; halaman kosong `(tidak ada teks terdeteksi)` |
| Penulisan | Atomik (berkas sementara + `os.replace`), SHA-256 sumber, tidak menimpa sumber, `--overwrite` eksplisit |
| Lapisan domain | `resume_medis` dan `berkas_klaim` (tidak diunggah): parsing resume medis / berkas klaim gabungan, status `PERLU_DITINJAU`, JSON, anonimisasi opsional |
| Error | OCR gagal di satu halaman → seluruh dokumen gagal; tanpa timeout; OCR berjalan di proses yang sama |

## 2. Perbedaan dari versi 3 (referensi sebelumnya)

| Topik | Versi 3 (lama) | Versi 4 (baru) | Arti untuk DPRS |
|---|---|---|---|
| Peran MarkItDown | Konverter utama; PDF tanpa halaman OCR **dikonversi ulang** dengan MarkItDown | Hanya untuk format non-PDF. Semua PDF lewat PyMuPDF | Satu jalur ekstraksi PDF, sesuai rencana DPRS (MarkItDown tetap bukan dependensi) |
| Teks native | `get_text("text", sort=True)` | `get_text("words")` + rekonstruksi baris/kolom | Tata letak tabel dan formulir klaim lebih terjaga. Diadopsi sebagai ide untuk M5 |
| Deteksi OCR | Hanya jumlah karakter < 30 | Jumlah karakter + rasio karakter rusak + dominasi gambar | Menutup 3 dari 5 kasus gagal di §4. Jadi **baseline** algoritma DPRS |
| Tesseract | Mencari `tesseract.exe`, lalu **mengubah `PATH` proses** | Mencari **folder tessdata** dan meneruskannya sebagai argumen; PATH tidak disentuh; `tesseract.exe` tidak wajib | Kandidat A (PyMuPDF) kini cocok dengan syarat tanpa Admin dan tanpa ubah PATH |
| DPI | Tetap 300 | Adaptif terhadap ukuran halaman (batas 5000 px) | Kendali memori per halaman; penting untuk worker paralel |
| Rotasi | Tidak ditangani | `remove_rotation()` | Normalisasi orientasi sebelum ekstraksi |
| Input gambar | Tidak | Ya (via `convert_to_pdf`) | Di luar cakupan M4 kecuali diminta (asumsi) |
| Validasi | Bahasa diperiksa di awal | Bahasa diperiksa saat OCR dibutuhkan; PDF terkunci/kosong ditolak | Masuk ke status dokumen DPRS (`failed` dengan alasan jelas) |
| Label sumber | `OCR` / `native text` | `OCR` / `teks asli` | DPRS tetap memakai nilai mesin `native`/`ocr` di metadata; label Indonesia hanya di tampilan |
| Penulisan | Tulis biasa | Atomik + SHA-256 | Sudah ada di M1 (`atomic_write_*`, SHA-256 di DOCUMENT_STANDARD) |

Yang **tidak berubah**: OCR per halaman, mode `auto/off/force`, `ind+eng`, `full=True`, satu halaman gagal = dokumen gagal, tanpa timeout, satu proses.

## 3. Prinsip yang diadopsi DPRS (arahan user 2026-12-10)
1. Ekstraksi teks native PDF lebih dulu, sebelum memutuskan OCR.
2. Deteksi kebutuhan OCR **per halaman**.
3. Mode `auto`, `off`, `force`.
4. OCR memakai PyMuPDF `get_textpage_ocr()` dengan Tesseract (tessdata yang sudah ada).
5. Bahasa `ind+eng` (default `DPRS_OCR_LANG`).
6. Folder tessdata ditemukan lewat konfigurasi lokal (`.env`), tanpa mengubah PATH Windows.
7. DPI OCR disesuaikan dengan ukuran halaman untuk mengendalikan memori.
8. Hasil mempertahankan pemisahan halaman dan sumber teks (native atau OCR) per halaman.
9. Semua pemrosesan lokal.

## 4. Adaptasi untuk DPRS (bukan salinan)

| `convert.py` v4 | DPRS (M4/M5) | Alasan |
|---|---|---|
| Satu proses, sinkron, per berkas | Job batch, antrean di DuckDB lewat single writer, worker **proses** paralel adaptif (ADR-06/07/27) | Ribuan berkas, RAM terbatas |
| `get_textpage_ocr()` di proses yang sama, tanpa timeout | OCR di proses worker; timeout per halaman dengan menghentikan dan menyalakan ulang worker; halaman lain tidak terdampak | `get_textpage_ocr()` tidak punya timeout dan crash di MuPDF/Tesseract ikut menjatuhkan prosesnya |
| OCR gagal → dokumen gagal | Gagal per halaman → dokumen `partial`; retry per halaman dengan batas | Satu halaman rusak tidak membuang halaman lain |
| Hasil di memori, ditulis di akhir | Checkpoint per halaman (`documents/<id>/pages/NNNN.txt`), Markdown dirakit di akhir (ARCHITECTURE §4.1) | Resume setelah crash/mati listrik |
| `find_tessdata()` dengan banyak kandidat | `DPRS_TESSDATA_DIR` di `.env` sebagai sumber utama; kandidat v4 (folder di samping `DPRS_TESSERACT_CMD`, `%LOCALAPPDATA%`, `Program Files`) sebagai **saran** saat setup/health check, bukan pencarian diam-diam saat batch | Konfigurasi eksplisit dan dapat diaudit; tetap tanpa PATH |
| `TESSDATA_PREFIX` dari environment | Tidak dibaca otomatis; bila perlu diisi lewat `DPRS_TESSDATA_DIR` | Hindari ketergantungan pada environment global (bisa milik `markitdown-project`) |
| Batas 5000 px tetap | `DPRS_OCR_DPI` (300) + `DPRS_OCR_MAX_RENDER_PX` (5000) dapat diatur; DPI aktual disimpan per halaman | Dikalibrasi bersama jumlah worker dan RAM |
| `page_needs_ocr()` 3 aturan | Baseline aturan v4 + sinyal tambahan §5; ambang dapat diatur; alasan disimpan per halaman | Dapat diaudit dan dikalibrasi |
| `words_to_lines()` | Ide dipakai ulang (implementasi sendiri, dites) di M5 untuk native dan OCR | Kolom tabel/formulir klaim tetap terbaca |
| Komentar `Halaman n \| Sumber` + blok kode | Komentar `<!-- dprs:page n=… method=native\|ocr reason=… dpi=… -->` sesuai `dprs.document/1`; blok kode vs tabel Markdown diputuskan di M5 | Satu format standar untuk review, ekspor, DESKON |
| `resume_medis`, `berkas_klaim`, JSON, anonimisasi | **Tidak diambil** untuk M4/M5. Parsing domain menjadi bahan referensi M8 (metadata) bila user menyediakan modulnya | Di luar cakupan OCR; modul tidak tersedia |
| Input gambar dan MarkItDown untuk DOCX/XLSX | Tidak di M4 (asumsi: berkas klaim BPJS berupa PDF). Dapat ditambah kemudian | Fokus |

## 5. Deteksi halaman: baseline v4 + sinyal tambahan
Aturan v4 menjadi titik awal. Kasus yang masih perlu sinyal tambahan:

| Kasus | v4 | Tambahan DPRS |
|---|---|---|
| Scan dengan header/footer digital | Tertangani bila gambar > 60% dan teks < 300 karakter | Juga periksa letak teks: hanya di pinggir sementara gambar menutup bagian tengah |
| Font tanpa peta Unicode | Tertangani (`U+FFFD`, private-use) | Tambah pola `(cid:N)` dan karakter kontrol |
| Layer OCR bawaan scanner berkualitas buruk | Tidak (teks > 300 karakter dianggap native) | `word_quality` (proporsi token wajar) dan deteksi teks tak terlihat (render mode 3) |
| Halaman digital tipis yang sah (mis. hanya nomor SEP) | < 30 karakter → di-OCR | Tanpa gambar dominan dan kualitas baik → native (`text_layer_ok`) |
| Formulir: label digital, isian tulisan tangan/scan | Tidak | Gambar sedang + teks label → `uncertain`, ditandai untuk review; OCR + native disimpan berdampingan |

Urutan keputusan (draf, ambang dapat diatur):

| Urutan | Kondisi | Metode | `reason` |
|---|---|---|---|
| 1 | Mode `force` | OCR | `forced` |
| 2 | Karakter rusak > 10% atau `word_quality` rendah | OCR | `bad_text_layer` |
| 3 | Gambar terbesar > 60% halaman dan teks < 300 karakter (aturan v4), atau teks hanya di pinggir | OCR | `image_dominant` |
| 4 | Hanya teks tak terlihat (layer scanner) | native bila lolos 2, selain itu OCR | `scanner_ocr_layer` |
| 5 | Teks native berkualitas baik, tanpa gambar dominan (termasuk halaman tipis) | native | `text_layer_ok` |
| 6 | Tanpa teks dan tanpa gambar | `none` | `blank_page` |
| 7 | Karakter < 30 dan ada gambar (aturan v4), atau ragu | OCR | `low_text` / `uncertain` |

Mode `off`: langkah 2, 3, 7 tidak di-OCR; halaman ditandai `needs_ocr=true`.
Kalibrasi pada sampel berlabel (100–200 halaman nyata, diproses lokal, tidak di-commit). Teks tidak pernah dikoreksi otomatis; normalisasi nomor SEP (`O`/`0`) hanya untuk pencocokan di M8.

## 6. Engine OCR dan benchmark M4
Prinsip 4 menetapkan PyMuPDF `get_textpage_ocr()` sebagai mekanisme OCR acuan. **Asumsi (perlu konfirmasi):** benchmark M4 tetap dijalankan, kini untuk menetapkan parameter dan memastikan stabilitas, dengan Tesseract CLI sebagai pembanding dan kandidat fallback (mis. halaman yang berulang kali timeout).

| | PyMuPDF `get_textpage_ocr` (utama) | Tesseract CLI (pembanding/fallback) |
|---|---|---|
| Butuh | hanya `tessdata` | `tesseract.exe` + `tessdata` |
| Tanpa Admin / tanpa PATH | ya (`tessdata=` argumen) | ya (path di `.env`) |
| Timeout per halaman | lewat kill proses worker | kill subprocess |
| Crash engine | menjatuhkan worker (worker di-restart) | proses terpisah |
| Confidence per kata | tidak langsung | ya (TSV) |
| Versi Tesseract | tertanam di PyMuPDF | yang terpasang |

Yang diukur tetap 6 aspek di `docs/ENVIRONMENT.md` §4, ditambah: DPI adaptif terhadap RAM puncak, dan kecocokan `tessdata` yang terpasang dengan Tesseract tertanam di PyMuPDF.

## 7. Dampak ke dokumen lain
- `ARCHITECTURE.md` ADR-11: diperbarui (PyMuPDF sebagai acuan, tessdata via `.env`, DPI adaptif).
- `ENVIRONMENT.md` §4: kandidat A hanya butuh tessdata; variabel `DPRS_TESSDATA_DIR`, `DPRS_OCR_MAX_RENDER_PX` direncanakan untuk M4.
- `DATABASE.md` (M4): kolom `pages.method`, `pages.reason`, `pages.dpi`, `pages.signals` (JSON).
- `DOCUMENT_STANDARD.md` (M5): atribut `reason` dan `dpi` pada komentar halaman.
- **Tidak ada perubahan pada implementasi M1.** Health check M1 tetap memeriksa `tesseract --list-langs`; pemeriksaan `tessdata` ditambah di M4.
