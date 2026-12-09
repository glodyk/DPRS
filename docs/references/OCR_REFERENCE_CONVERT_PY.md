# Referensi Teknis OCR: `convert.py` (script lama)

Status: referensi untuk Milestone 4 (Processing Engine) dan 5 (Markdown Engine). **Bukan kode DPRS** dan tidak disalin ke repositori.
Sumber: `D:\MSSQL\markitdown-project\convert.py` milik user (279 baris), dianalisis 2026-12-09.

## 1. Ringkasan script
CLI satu file: satu dokumen masuk, satu Markdown keluar.

| Aspek | Perilaku |
|---|---|
| Konversi umum | Microsoft MarkItDown (`markitdown[all]`) untuk semua format |
| PDF + OCR | PyMuPDF; per halaman: `get_text("text", sort=True)`; jika karakter non-spasi `< --min-text-chars` (default 30) → OCR |
| Mode OCR | `auto` (default), `off` (MarkItDown saja), `force` (OCR semua halaman) |
| Mesin OCR | `page.get_textpage_ocr(language="ind+eng", dpi=300, full=True, tessdata=...)`. Ini memakai **Tesseract yang tertanam di MuPDF** (hanya butuh folder `tessdata`), bukan `tesseract.exe` |
| Lokasi Tesseract | `shutil.which("tesseract")` lalu kandidat Windows: `%LOCALAPPDATA%\Tesseract-OCR`, `C:\Program Files\Tesseract-OCR`, `C:\Program Files (x86)\Tesseract-OCR` |
| Validasi bahasa | Memeriksa `ind.traineddata` dan `eng.traineddata` di `tessdata` sebelum mulai |
| Output | `# <nama file>`, lalu per halaman `<!-- Page n \| Source: OCR/native text -->`, dipisah `---`. Halaman kosong → `*No text detected on this page.*` |
| Jalur khusus | Jika **tidak ada** halaman yang di-OCR, hasil PyMuPDF dibuang dan PDF dikonversi ulang dengan MarkItDown |
| Error | OCR gagal di satu halaman → seluruh dokumen gagal |

## 2. Prinsip yang dipertahankan di DPRS (arahan user)
1. Deteksi text layer **per halaman**.
2. Halaman digital → ekstraksi native (PyMuPDF, urutan baca `sort=True`).
3. Halaman scan → Tesseract OCR.
4. Mode `auto` dan `force` (ditambah `off` = native saja, halaman scan ditandai `needs_ocr`).
5. Bahasa default `ind+eng` (sudah menjadi default `DPRS_OCR_LANG`).
6. Setiap halaman membawa metadata metode ekstraksi.
7. Urutan halaman dipertahankan.

## 3. Yang diadaptasi, bukan disalin

| Script lama | DPRS | Alasan |
|---|---|---|
| Satu dokumen, sinkron, CLI | Job batch, antrean SQLite, worker proses adaptif (ADR-06/07) | Ribuan berkas, RAM terbatas |
| OCR gagal → dokumen gagal | Gagal per halaman → dokumen `partial`; retry per halaman dengan batas | Satu halaman rusak tidak boleh membuang 100 halaman lain |
| Hasil di memori, ditulis di akhir | Checkpoint per halaman (`documents/<id>/pages/NNNN.txt`), Markdown dirakit di akhir, tulis atomik | Recovery setelah crash/mati listrik |
| Tanpa timeout | Timeout per halaman OCR | Halaman macet tidak menahan batch |
| Mengubah `os.environ["PATH"]` saat runtime | Lokasi dari `DPRS_TESSERACT_CMD` / `DPRS_TESSDATA_DIR` di `.env`, diteruskan langsung ke engine; PATH tidak diubah | Persyaratan user: tanpa perubahan PATH global, tanpa Admin (ENVIRONMENT.md) |
| Dua format output (PyMuPDF vs MarkItDown) tergantung ada/tidaknya OCR | **Satu format** `dprs.document/1` untuk semua dokumen | Konsistensi untuk review, ekspor, dan DESKON |
| Konversi ulang dengan MarkItDown untuk PDF digital | Tidak dipakai (lihat §5) | Proses ganda, dependensi berat, format tidak konsisten |
| Hanya metode per halaman | Metode + alasan + sinyal deteksi + confidence per halaman | Dapat diaudit dan dikalibrasi |

**Diadopsi langsung (sebagai ide):** daftar kandidat lokasi Tesseract di Windows (termasuk instalasi per-user di `%LOCALAPPDATA%`) sebagai fallback bila `DPRS_TESSERACT_CMD` tidak diisi; pemeriksaan file `*.traineddata` sebelum batch dimulai; `sort=True` untuk urutan baca.

## 4. Deteksi halaman: lebih dari jumlah karakter
Aturan `karakter < 30 → OCR` keliru pada kasus berikut:

| Kasus | Akibat aturan lama |
|---|---|
| Hasil scan dengan header/footer/nomor halaman digital (mis. dicetak ulang oleh SIMRS) | Ada > 30 karakter → tidak di-OCR, isi scan hilang |
| Scanner menyisipkan layer OCR berkualitas buruk (teks tak terlihat) | Dianggap digital, teks sampah dipakai |
| Font tanpa peta Unicode (`(cid:123)`, `�`, karakter private-use) | Dianggap digital, hasil tidak terbaca |
| Halaman digital tipis yang sah (mis. lampiran berisi satu tabel kecil atau hanya nomor SEP) | < 30 karakter → OCR tidak perlu, dan berisiko lebih buruk dari teks native |
| Formulir: label digital, isian tulisan tangan/scan | Hanya label yang terambil |

### 4.1 Sinyal per halaman (murah, tanpa render)
Semua dihitung dari PyMuPDF tanpa merender halaman:
- `native_chars`: karakter non-spasi dari `get_text()`.
- `garbage_ratio`: proporsi karakter `U+FFFD`, private-use, kontrol, dan pola `(cid:N)`.
- `word_quality`: proporsi token yang terlihat seperti kata/angka wajar (alfanumerik Latin, panjang wajar).
- `text_area_ratio`: luas gabungan bbox blok teks ÷ luas halaman (`get_text("blocks")`).
- `image_area_ratio`: luas gabungan gambar ÷ luas halaman (`get_image_info()`).
- `image_text_overlap`: apakah teks native hanya berada di pinggir (header/footer) sementara gambar menutupi bagian tengah.
- `invisible_text`: teks dengan render mode 3 (layer OCR bawaan scanner), dari `get_texttrace()`.
- `vector_drawings`: jumlah garis/kotak (`get_drawings()`): tabel dan formulir digital biasanya kaya vektor dan tidak butuh OCR.

### 4.2 Keputusan (draf, ambang dapat diatur dan dikalibrasi)
| Urutan | Kondisi | Metode | `reason` |
|---|---|---|---|
| 1 | Mode `force` | OCR | `forced` |
| 2 | `garbage_ratio` tinggi atau `word_quality` rendah | OCR | `bad_text_layer` |
| 3 | `image_area_ratio` besar dan teks native hanya di pinggir/sedikit dibanding area gambar | OCR | `image_dominant` |
| 4 | Hanya teks tak terlihat (layer scanner) | native jika kualitas lolos 2; jika tidak, OCR | `scanner_ocr_layer` |
| 5 | Ada teks native berkualitas baik, tanpa gambar dominan (termasuk halaman tipis dan tabel vektor) | native | `text_layer_ok` |
| 6 | Tidak ada teks dan tidak ada gambar | `none` (halaman kosong) | `blank_page` |
| 7 | Selain itu (ragu) | OCR | `uncertain` |

Mode `off`: langkah 2, 3, dan 7 tidak di-OCR; halaman ditandai `needs_ocr=true` agar terlihat di review.

### 4.3 Audit dan kalibrasi
- Semua sinyal + `reason` disimpan di tabel `pages` dan di komentar halaman Markdown (`<!-- dprs:page n=3 method=ocr reason=image_dominant ... -->`).
- Bila OCR dijalankan pada halaman yang juga punya teks native, **keduanya disimpan** agar dapat dibandingkan di Document Review (M6).
- Pengguna dapat memaksa OCR per dokumen atau per halaman dari UI.
- Ambang awal dikalibrasi pada **sampel berlabel** (target 100–200 halaman nyata dari beberapa RS, diproses dan dilabeli secara lokal, tidak di-commit). Kriteria penerimaan M4 akan memuat akurasi deteksi pada sampel ini.

### 4.4 Nomor SEP, tabel, dan formulir
- Nomor SEP (mis. `0001R0011025V000123`) umumnya ada di halaman digital. Aturan 5 memastikan halaman tipis dengan nomor SEP tetap native, sehingga tidak ada risiko salah baca OCR seperti `O`/`0` atau `I`/`1`.
- Teks **tidak pernah dikoreksi otomatis**. Normalisasi khusus nomor SEP (toleransi `O`/`0`) hanya dipakai saat *pencocokan* metadata di M8, bukan untuk mengubah teks hasil ekstraksi.
- Tabel: PyMuPDF `page.find_tables()` dievaluasi di M5 untuk menghasilkan tabel Markdown dari halaman digital. Untuk halaman OCR, Tesseract dijalankan dengan segmentasi halaman yang mempertahankan tata letak (`--psm` dievaluasi di M4).

## 5. Keputusan terbuka untuk M4 (akan diputuskan dengan benchmark)

**a. Mesin OCR: Tesseract CLI (ADR-11) vs OCR bawaan PyMuPDF (script lama)**

| | Tesseract CLI (subprocess) | PyMuPDF `get_textpage_ocr` |
|---|---|---|
| Butuh | `tesseract.exe` + tessdata | hanya tessdata |
| Timeout per halaman | ya (kill proses) | tidak ada |
| Crash Tesseract | proses terpisah, worker aman | ikut menjatuhkan worker |
| Confidence per kata | ya (output TSV) | tidak langsung |
| Kontrol `--psm`/`--oem` | penuh | terbatas |
| Overhead | spawn proses per halaman (~ms) | lebih kecil |
| Versi Tesseract | sesuai instalasi | sesuai yang tertanam di MuPDF |

**Keputusan user (2026-12-09):** engine belum ditetapkan. Keduanya dibenchmark di awal M4 di laptop user, memakai instalasi Tesseract yang sudah ada, dari aspek kualitas OCR, RAM, kecepatan, stabilitas batch, timeout/recovery, dan kemudahan instalasi tanpa Administrator. Hasilnya menetapkan engine utama dan fallback (lihat `docs/ENVIRONMENT.md` §4). Processor dibuat agar engine dapat dipilih lewat konfigurasi.

**b. MarkItDown:** tidak dijadikan dependensi. Fungsinya untuk PDF sudah dicakup PyMuPDF, dan `markitdown[all]` menarik banyak dependensi. Dapat dievaluasi ulang jika kelak DPRS perlu memproses format lain (DOCX/XLSX).

## 6. Dampak ke dokumen lain (saat M4/M5 dimulai)
- `ARCHITECTURE.md`: ADR baru tentang mesin OCR dan algoritma deteksi.
- `DATABASE.md`: kolom `pages.reason`, `pages.signals_json`, `pages.native_text_path` di samping teks OCR.
- `DOCUMENT_STANDARD.md`: atribut `reason` pada komentar halaman.
- Tidak ada perubahan pada M1.
