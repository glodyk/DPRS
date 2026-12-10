# DPRS — Analisis Awal & Rancangan Milestone 1

> **Catatan (2026-12-09):** dokumen ini adalah analisis awal. Keputusan selanjutnya menggantikan sebagian isinya: database memakai **DuckDB**, bukan SQLite/SQLAlchemy/Alembic (ADR-04), dan engine OCR ditentukan lewat benchmark M5 Extraction Engine (ADR-11). Lihat `ARCHITECTURE.md` untuk keputusan terkini.
>
> **Catatan (2026-12-10):** nomor milestone di dokumen ini (M3–M9, M5b) adalah *penomoran lama*. Roadmap yang berlaku adalah roadmap sementara M3–M12 di `PROJECT_STATUS.md`, beserta pemetaan nomor lama ke baru.

Status: **DRAF v3 untuk direview** (belum ada kode aplikasi; sudah memasukkan analisis video)
Tanggal: 9 Desember 2026
Penyusun: Claude (Software Architect / Tech Lead)
Reviewer: Dody Goutama, ChatGPT (System Analyst)

Penanda yang dipakai di dokumen ini:
- **[A-xx] ASUMSI** — keputusan sementara, perlu dikonfirmasi.
- **[Q-xx] PERTANYAAN** — informasi yang belum diketahui.
- **[R-xx] RISIKO** — risiko teknis beserta mitigasinya.

---

## 1. Analisis video demonstrasi

**Sumber:** video 18 menit 5 detik, direkam dengan ponsel dari layar proyektor saat presentasi. Resolusi 848×464, sehingga **sebagian besar teks kecil tidak terbaca**. Narasi audio ada, tetapi belum dapat ditranskripsi (model speech-to-text lokal tidak dapat diunduh dari lingkungan kerja ini). Analisis di bawah berasal dari 90 frame (setiap 12 detik) ditambah beberapa frame kunci.

Tingkat keyakinan: **[J] jelas terlihat**, **[K] kemungkinan besar**, **[D] dugaan** (teks kabur).

### Identitas aplikasi asli
- Nama: **"SIPEKA Klaim"** dengan header hijau dan angka versi (tidak terbaca) [J].
- Berjalan di **Google Chrome di Windows 11** [J]. Tampak seperti satu halaman web (single page) [K]. Ada indikasi pemrosesan dilakukan **di browser** (PDF diunggah/dipilih lewat dialog browser, bukan path server) [K].
- Tombol "Ask Gemini" di pojok kanan atas adalah fitur bawaan Chrome, **bukan** bagian aplikasi [J].

### Linimasa video
| Waktu | Yang terlihat |
|---|---|
| 00:00–00:36 | Halaman awal: 3 tab mode di atas, kotak instruksi, tombol biru **"Unggah rekap (.txt / .xlsx)"**, dua tombol besar **"Klik untuk pilih FOLDER berisi berkas PDF"** dan **"atau pilih beberapa berkas PDF (tanpa folder)"** [J]. |
| 00:36–02:00 | Setelah folder dipilih: ringkasan **"7834 berkas • 7836 dicurigai (< 2000 KB) • 0 selesai"** [K]; input **"Tandai berkas di bawah [2000] KB sebagai 'dicurigai'"** [K]; daftar berkas dengan checkbox, nama file (nomor SEP .pdf), ukuran (766.8 KB, dst.), badge merah **"Dicurigai"** [J]. Tombol: pilih yang dicurigai, pilih semua, kosongkan pilihan, urutkan ukuran terkecil, hapus daftar [K]. Input jumlah sampel (mis. 500) + tombol hijau "Ambil/Pilih N berkas" → bar biru bawah **"500 berkas dipilih"** + tombol **"Verifikasi berkas terpilih"** [J]. |
| 02:12 | Header **SIPEKA Klaim** dengan 4 kartu statistik: **FILE, LENGKAP, TIDAK LENGKAP, GAGAL BACA** [J]. |
| 02:24–02:48 | Dialog Windows "Open" memilih file rekap (.txt/.xlsx) [J]. Setelah itu muncul kartu: **7.834 SEP terdaftar**, 7.834 berkas …, dan beberapa penghitung 0 termasuk **"tidak ada di rekap"** [K]. |
| 03:00–04:48 | Layar verifikasi: area "Seret file PDF ke sini, atau klik untuk pilih" (menyebut folder RI dan folder RJ) [K]; progres bertahap (membaca PDF → mengenali dokumen → memeriksa) [K]; checkbox **"OCR otomatis untuk halaman tanpa teks (OCR memakan waktu)"** [K]; filter status "Semua berkas (500)", urutan "Urutan unggah", pencarian "Cari nama berkas" [K]; tombol hijau simpan, hijau **Excel (.xlsx)**, biru **"Unduh seluruh hasil (CSV)"** [K]; ringkasan "N file • N lengkap • N tidak lengkap" [K]. |
| 03:00 dst. | **Panel kiri: aturan per jenis dokumen**, dikelompokkan "RS — Rawat Inap" / "RS — Rawat Jalan": Surat Eligibilitas Peserta (SEP), Resume Medis / Ringkasan Pulang, Berkas Klaim Individual (INA-CBG), Resep Obat / Farmasi, Rincian Biaya / Tagihan, Hasil Penunjang (Lab/Radiologi), Surat Rujukan; masing-masing berisi **daftar kata kunci** yang dapat diedit [K]. |
| 03:36–04:48 | Daftar hasil per berkas: nama file, dropdown jenis layanan ("RS — Rawat Jalan"), badge (mis. "OCR"/"teks"), **"LENGKAP • 2 CATATAN"**, badge hijau **"Sesuai rekap"** [K]; baris keterangan di bawahnya [D]. |
| 05:00–09:00 | **Tampilan detail berkas**: PDF viewer di tengah (navigasi halaman, zoom, dropdown halaman berlabel jenis dokumen mis. "Hal 2 – Resume Medis") [J]; panel kanan: tiap jenis dokumen dengan **nomor halaman yang terdeteksi** ("Hal 1", "Hal 2, 3") dan status "Ditemukan", serta checkbox **"Tidak berlaku (N/A)"** [K]. Bagian **"Bandingkan dengan rekap"**: No. SEP, nama peserta, No. RM, jenis rawat, tgl masuk, tgl pulang, kode INA-CBG, tarif, kelas, masing-masing bertanda **Sesuai / tidak** [K]. Contoh dokumen: Resume Medis RS, SEP BPJS dengan barcode/QR [J]. |
| 07:12–09:24 | Dropdown filter status berisi banyak opsi berjumlah (lengkap, tidak lengkap, per dokumen yang kurang, gagal baca, dsb.) [K]. |
| 10:00 | Dialog konfirmasi browser ("This page says…") [J] — kemungkinan konfirmasi hapus/simpan. |
| 10:24–11:48 | Daftar dikosongkan; pengeditan aturan kata kunci di panel kiri (chip kata kunci merah) [K]. |
| 12:00–12:48 | Kembali ke halaman awal dan memilih folder lain [J]. |
| 13:24–15:00 | **Modul pengingat** per RS: teks penjelasan, isian nama RS/faskes, periode (mis. "Oktober 2026"), tanggal, catatan; tombol biru, merah **"Kirim … Telegram"**, dan "Salin pengingat" [K]; tabel berkas tidak lengkap [K]. |
| 15:12 | Dialog browser berisi daftar berkas tidak lengkap per file [K]. |
| 15:36–18:05 | **Aplikasi Telegram**: grup bernama "Pengingat …" menerima pesan dari bot **"SIPEKA Pengingat"**: "Berkas [RS] belum lengkap – Oktober 2026", tanggal, jumlah berkas tidak lengkap, **"Kekurangan dokumen: Rincian Biaya / Tagihan 4, Berkas Klaim Individual (INA-CBG) 2, Resume medis 1"** [K]. |

## 2. Fitur dan workflow yang benar-benar terlihat

**Temuan utama: aplikasi asli adalah alat _verifikasi kelengkapan berkas klaim_, bukan terutama alat konversi PDF ke Markdown.**

Workflow aplikasi asli (rekonstruksi):
1. Unggah **file rekap klaim** (.txt/.xlsx, kemungkinan ekspor E-Klaim/INA-CBG) berisi daftar SEP.
2. Pilih folder PDF (atau beberapa file). Nama file = nomor SEP. Folder RI/RJ menentukan jenis layanan.
3. Aplikasi menandai berkas **"dicurigai" berdasarkan ukuran file** (< 2000 KB, ambang dapat diubah).
4. User memilih berkas (semua, yang dicurigai, atau **sampel N berkas**) lalu klik "Verifikasi".
5. Tiap PDF dibaca per halaman (teks native; OCR opsional untuk halaman tanpa teks).
6. Tiap halaman **diklasifikasikan ke jenis dokumen dengan aturan kata kunci** (SEP, Resume Medis, INA-CBG, Resep, Rincian Biaya, Penunjang, Rujukan). Aturan berbeda untuk Rawat Inap dan Rawat Jalan.
7. Berkas dinilai **LENGKAP / TIDAK LENGKAP / GAGAL BACA**, dengan catatan dokumen yang kurang. User dapat menandai dokumen "Tidak berlaku (N/A)".
8. Data yang terbaca dari PDF **dicocokkan dengan rekap** (No. SEP, nama, No. RM, tanggal, kode INA-CBG, tarif, kelas).
9. Review per berkas: PDF viewer + daftar jenis dokumen per halaman + hasil pencocokan.
10. Export **Excel dan CSV**.
11. Kirim **pengingat kekurangan berkas ke RS lewat Telegram**.

Yang **tidak terlihat** di video: konversi ke Markdown, tampilan Markdown, dashboard terpisah dengan grafik, job queue/monitor RAM, pengaturan Tesseract/DPI, ekspor TXT, retry job, repository dokumen lintas batch (data tampak hanya untuk sesi berjalan).

## 3. Perbandingan dengan kebutuhan

| Fitur | Video | Spesifikasi Anda | Catatan |
|---|---|---|---|
| Input banyak PDF / folder | ✅ (unggah via browser) | ✅ (scan folder lokal) | Spesifikasi lebih kuat untuk ribuan file (tanpa salin/unggah). |
| Metadata dari folder (RS, RI/RJ) | ✅ sebagian (RI/RJ) | ✅ | Sesuai. |
| Nama file = nomor SEP | ✅ | ❌ belum disebut | **Usul ditambahkan** ke M3. |
| Tanda "dicurigai" berdasarkan ukuran | ✅ | ❌ | Murah, **usul ditambahkan** ke M3. |
| Sampling N berkas | ✅ | ❌ | **Usul ditambahkan** ke M4. |
| Text layer vs OCR | ✅ (OCR opsional) | ✅ | Sesuai. |
| PDF → Markdown | ❌ | ✅ inti | Tambahan dari Anda; tetap berguna sebagai dasar klasifikasi dan audit. |
| Klasifikasi halaman ke jenis dokumen (kata kunci) | ✅ **inti** | ❌ ("jangan pakai AI untuk klasifikasi") | Berbasis aturan, **bukan AI**, jadi tidak bertentangan. **Perlu keputusan Anda.** |
| Status LENGKAP / TIDAK LENGKAP | ✅ **inti** | ❌ (tahap 1 tanpa penilaian klaim) | Ini cek kelengkapan administratif, bukan analisis medis atau kelayakan bayar. **Perlu keputusan Anda.** |
| Impor rekap .txt/.xlsx & pencocokan data | ✅ **inti** | ❌ | Butuh contoh file rekap. **Perlu keputusan Anda.** |
| PDF viewer + panel hasil | ✅ | ✅ (PDF + Markdown) | Sesuai, panel kanan bisa menampilkan keduanya. |
| Filter, pencarian, statistik | ✅ | ✅ | Sesuai. |
| Export Excel | ✅ | ✅ | Sesuai. |
| Export CSV / TXT | CSV | TXT | Mudah mendukung keduanya. |
| Pengingat via Telegram | ✅ | ❌ | **Mengirim data ke layanan eksternal**, bertentangan dengan prinsip local-first. Usul: hanya "Salin teks pengingat" (tanpa kirim otomatis) kecuali Anda setuju eksplisit, dan isi pesan tanpa data pasien. |
| Dashboard, job queue, monitor RAM, retry, recovery | ❌ tidak terlihat | ✅ | Tambahan dari Anda; penting untuk 7.000+ berkas. |
| Persistensi lintas sesi (SQLite) | ❌ tidak terlihat | ✅ | Tambahan dari Anda. |

**Kesimpulan:** spesifikasi Anda membangun "mesin" pemrosesan yang lebih kokoh, tetapi **belum mencakup fungsi utama aplikasi asli** (cek kelengkapan berkas per jenis dokumen + pencocokan rekap). Karena target pertama adalah "mereplikasi fungsi utama aplikasi asli sedekat mungkin", saya mengusulkan menambah milestone berikut setelah M5, tanpa mengubah M1:

- **M5b — Document Classifier (berbasis aturan):** klasifikasi tiap halaman ke jenis dokumen dengan kata kunci yang dapat diedit per jenis layanan; status LENGKAP/TIDAK LENGKAP/GAGAL BACA; tanda N/A manual.
- **M6 — Document Review** (diperluas): PDF viewer + daftar jenis dokumen per halaman + Markdown.
- **M7 — Reporting** (diperluas): Excel, CSV, TXT.
- **M8 — Rekap Matching:** impor rekap .txt/.xlsx, pencocokan No. SEP dan field lain, status "tidak ada di rekap".
- **M9 — Pengingat (opsional):** teks pengingat per RS untuk disalin; integrasi Telegram hanya jika disetujui.

Seluruh fitur tersebut tetap **deterministik, lokal, tanpa AI**.

## 4. Informasi yang belum diketahui

### Lingkungan pengguna
- **[Q-01]** Sistem operasi laptop pengguna: Windows, macOS, atau Linux? (Video menunjukkan **Windows 11 + Chrome**, jadi saya asumsikan itu target utama **[A-02]**.)
- **[Q-02]** Spesifikasi laptop minimum: RAM (8 GB?), jumlah core CPU, SSD/HDD.
- **[Q-03]** Apakah pengguna boleh menginstal Python, Node.js, dan Tesseract sendiri, atau butuh installer sekali klik?

### Volume dan karakteristik dokumen
- **[Q-04]** Volume tipikal: berapa PDF per batch, berapa halaman per PDF, ukuran file terbesar?
- **[Q-05]** Proporsi PDF hasil scan vs PDF digital (punya text layer)? Ada PDF campuran (sebagian halaman scan)?
- **[Q-06]** Apakah ada PDF terenkripsi/berpassword, rusak, atau tulisan tangan?
- **[Q-07]** Kualitas scan (DPI asli, miring, cap/stempel menutupi teks)?

### Struktur folder dan metadata
- **[Q-08]** Apakah penamaan folder konsisten? Contoh variasi: `RAWAT_JALAN`, `RJ`, `Rawat Jalan`, `RAJAL`, `RITL`, `RANAP`. Perlu tabel alias.
- **[Q-09]** Apakah ada level folder tambahan (periode/bulan, nomor SEP, nama pasien) di bawah jenis pelayanan?
- **[Q-10]** Apakah 1 PDF = 1 dokumen (mis. SEP saja) atau 1 PDF = 1 berkas klaim lengkap? Apakah jenis dokumen (SEP, Resume, Billing) perlu dikenali dari nama file?
- **[Q-11]** Apakah dokumen perlu dikelompokkan per pasien/per klaim (mis. berdasarkan nomor SEP)? Jika ya, itu fitur tambahan di luar spesifikasi saat ini.

### Fitur
- **[Q-12]** Pencarian: cukup nama file/metadata, atau juga isi teks hasil OCR?
- **[Q-13]** Kolom Excel/TXT yang diinginkan (contoh format laporan dari aplikasi asli akan sangat membantu).
- **[Q-14]** Bahasa OCR: `ind` + `eng`? Perlu bahasa lain?
- **[Q-15]** Lokasi output: di dalam folder aplikasi, atau folder pilihan user (mis. drive D:)? Apakah PDF sumber disalin ke penyimpanan aplikasi atau cukup direferensikan dari lokasi asli? (Saya asumsikan **direferensikan, tidak disalin** **[A-03]**.)
- **[Q-16]** Apakah aplikasi ini akan didistribusikan ke pihak lain (rumah sakit/instansi lain) atau hanya dipakai internal? Penting untuk lisensi PyMuPDF (lihat R-09).

### Kode
- **[Q-17]** Di mana kode akan disimpan: repository GitHub (nama repo?) atau folder lokal di laptop Anda?

### Dari video
- **[Q-18]** ✅ Dijawab 2026-12-09: cek kelengkapan berkas + pencocokan rekap ikut direplikasi, dikerjakan setelah M5.
- **[Q-19]** Contoh file rekap (.txt/.xlsx) dengan data disamarkan: kolom apa saja, dari aplikasi apa (E-Klaim?).
- **[Q-20]** Daftar jenis dokumen wajib untuk Rawat Inap dan Rawat Jalan, beserta kata kunci pengenalnya (bisa difoto dari panel kiri aplikasi asli).
- **[Q-21]** Apakah narasi audio video berisi penjelasan penting? Jika ya, transkrip singkat atau screenshot layar penuh dari laptop presenter akan sangat membantu karena teks di video tidak terbaca.
- **[Q-22]** Fitur pengingat Telegram: perlu direplikasi, atau cukup salin teks?

## 5. Evaluasi arsitektur yang diusulkan

Secara umum **arsitektur yang diusulkan sudah tepat** untuk aplikasi lokal single-user. Berikut evaluasi per komponen:

| Komponen | Penilaian | Catatan / Penyesuaian |
|---|---|---|
| Local web app via localhost | ✅ Tepat | Backend wajib bind ke `127.0.0.1` saja (bukan `0.0.0.0`) agar data medis tidak terekspos ke jaringan. |
| Next.js + TS + Tailwind | ✅ Dengan catatan | Next.js saat ini versi 16.x. Untuk aplikasi lokal, fitur server Next.js (SSR, API routes) **tidak diperlukan**. Usulan: gunakan Next.js sebagai SPA (client components) dan semua logika di FastAPI. **[A-04]** Untuk rilis, pertimbangkan `output: "export"` sehingga FastAPI menyajikan file statis → cukup 1 proses, 1 port. Telemetri Next.js wajib dimatikan (`NEXT_TELEMETRY_DISABLED=1`). |
| FastAPI | ✅ Tepat | Async cocok untuk API + streaming progres (SSE/polling). |
| SQLite | ✅ Tepat | Aktifkan WAL mode. **Hanya proses utama yang menulis ke DB**; worker mengirim hasil ke proses utama. Ini mencegah error `database is locked`. |
| ORM | ➕ Usulan | SQLAlchemy 2.0 (typed) + Alembic untuk migrasi skema. Alasan: skema akan berkembang tiap milestone; migrasi terdokumentasi memudahkan review. **[A-05]** |
| PyMuPDF | ⚠️ Perhatikan lisensi | Teknis sangat baik (cepat, hemat memori, render per halaman). Namun lisensinya **AGPL-3.0** atau komersial. Aman untuk penggunaan internal; jika didistribusikan ke pihak lain, kode sumber harus dibuka di bawah AGPL atau membeli lisensi komersial. Lihat R-09 / Q-16. |
| Tesseract OCR | ✅ Tepat | Dipanggil sebagai proses eksternal (CLI). Butuh `ind.traineddata`. Gunakan Tesseract 5.x. |
| Job queue | ➕ Usulan | **Tidak** memakai Celery/Redis (berlebihan untuk single-user). Antrean disimpan di SQLite + `ProcessPoolExecutor`/multiprocessing di dalam proses backend. **[A-06]** |
| Worker | ➕ Usulan | **Proses**, bukan thread: PyMuPDF tidak thread-safe dan OCR bersifat CPU-bound. Set `OMP_THREAD_LIMIT=1` untuk Tesseract agar beberapa worker tidak saling berebut core. |
| Monitoring RAM | ➕ Usulan | `psutil` (satu-satunya dependensi tambahan untuk ini). |
| Konfigurasi | ➕ Usulan | `pydantic-settings`: nilai default → file `.env` → tabel `settings` di DB (untuk nilai yang diubah dari UI Settings). |
| Excel | ➕ Usulan | `openpyxl` (mode write-only untuk data besar). |
| PDF viewer (M6) | ➕ Usulan | `pdf.js` (via `react-pdf` atau langsung) agar navigasi halaman sinkron dengan panel Markdown. |
| Docker | ✅ Setuju opsional | Tidak dipakai di awal. Tesseract di Docker pada Windows menambah kerumitan (akses folder lokal). |
| Package manager | ➕ Usulan | Python: `uv` (cepat, lockfile). Node: `npm` (tanpa dependensi tambahan). **[A-07]** |

### Keputusan desain penting

1. **Ekstraksi per halaman, bukan per dokumen.** Deteksi text layer dilakukan per halaman: halaman dengan teks native cukup memakai teks native, halaman scan di-OCR. Ini menangani PDF campuran.
2. **Hasil per halaman disimpan sebagai checkpoint.** Markdown akhir dirakit dari hasil per halaman. Jika proses terhenti di halaman 37 dari 120, lanjut dari halaman 37.
3. **Identitas dokumen = hash SHA-256 konten + path.** File yang sama (hash sama) yang sudah sukses tidak diproses ulang. File yang berubah (hash berbeda) diproses ulang.
4. **Satu penulis DB.** Worker hanya menghitung; proses utama yang menyimpan ke SQLite.
5. **PDF sumber tidak pernah diubah atau dihapus** secara default (read-only).
6. **Tidak ada teks pasien di log.** Log hanya berisi ID dokumen, path relatif, status, durasi, dan pesan error teknis.

## 6. Struktur direktori final (usulan)

```
dprs/
├── README.md
├── .gitignore                  # mengecualikan data/, .env, node_modules, .venv
├── .env.example                # contoh konfigurasi, tanpa path absolut
├── docs/
│   ├── ARCHITECTURE.md         # keputusan arsitektur (ADR ringkas)
│   ├── PROJECT_STATUS.md       # progres per milestone
│   ├── DATABASE.md             # skema & ERD
│   ├── API.md                  # konvensi & endpoint /api/v1
│   ├── DOCUMENT_STANDARD.md    # document_id, metadata, format Markdown (kontrak data)
│   ├── INTEGRATION.md          # strategi integrasi DESKON
│   └── openapi.json            # diekspor dari FastAPI tiap milestone
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── migrations/             # Alembic
│   ├── app/
│   │   ├── main.py             # FastAPI app factory, lifespan
│   │   ├── api/                # router per modul: health, documents, jobs, settings, reports
│   │   ├── core/               # config, logging, storage (path resolver), ids (UUIDv7), errors
│   │   ├── db/                 # engine, session, base
│   │   ├── models/             # SQLAlchemy models
│   │   ├── schemas/            # Pydantic request/response
│   │   ├── repositories/       # akses DB (query) per entitas
│   │   ├── services/           # logika bisnis: scanner, job manager, reporting
│   │   └── processors/         # kode murni tanpa DB, dijalankan di worker
│   │       ├── pdf/            # inspeksi, ekstraksi native, render halaman
│   │       ├── ocr/            # wrapper Tesseract
│   │       └── markdown/       # normalisasi & generator Markdown
│   └── tests/
│       ├── unit/
│       ├── integration/
│       └── fixtures/           # PDF sintetis (tanpa data pasien asli)
├── frontend/
│   ├── package.json
│   ├── next.config.ts
│   ├── src/
│   │   ├── app/                # routes: /, /input, /processing, /repository, /review/[id], /reports, /settings
│   │   ├── components/         # layout (sidebar), ui, per-modul
│   │   ├── lib/                # api client, types, utils
│   │   └── types/
│   └── tests/
├── scripts/                    # dev.ps1 / dev.sh, check-tesseract, setup
└── data/                       # runtime, di-.gitignore, lokasi dapat diubah via DPRS_DATA_DIR
    ├── dprs.sqlite3
    ├── documents/<document_id>/ # document.md, meta.json, pages/0001.txt …
    ├── exports/
    ├── temp/
    └── logs/
```

Perubahan dari usulan awal dan alasannya:
- `processors/` dipisahkan tegas dari `services/`: processors adalah fungsi murni yang berjalan di proses worker (mudah diuji, tidak menyentuh DB); services mengorkestrasi dan menulis DB.
- `data/jobs/` dihapus: status job disimpan di SQLite. Hasil disimpan per `document_id` (bukan per nama RS) agar tetap stabil saat folder/nama RS berubah, dan siap diakses DESKON lewat API.
- `data/config/` dihapus: konfigurasi ada di `.env` (statis) + tabel `settings` (dari UI).
- `data/` berada di luar kode dan dapat dipindah (`DPRS_DATA_DIR`), sehingga data medis tidak pernah ikut ter-commit.
- Ditambah `docs/DATABASE.md` dan `docs/API.md` sesuai protokol kolaborasi.
- `migrations/` (Alembic) ditambahkan agar perubahan skema terdokumentasi.

## 7. Rencana implementasi Milestone 1 — Project Foundation

### Ruang lingkup
Fondasi yang bisa dijalankan dan diuji; **belum ada** fitur pemrosesan dokumen.

### Tugas
| # | Tugas | Output |
|---|---|---|
| 1.1 | Inisialisasi repository, `.gitignore`, `.env.example`, `README.md`, `docs/` | Struktur folder sesuai bagian 6 |
| 1.2 | Backend: `pyproject.toml` (uv), FastAPI app factory, lifespan, CORS hanya untuk `http://localhost:3000` (dev) | `uvicorn app.main:app` jalan di `127.0.0.1:8000` |
| 1.3 | Konfigurasi: `pydantic-settings` dengan path relatif terhadap `DPRS_DATA_DIR`; validasi saat startup; direktori data dibuat otomatis | `app/core/config.py` |
| 1.4 | Logging: format terstruktur ke console + file berotasi di `data/logs/` | `app/core/logging.py` |
| 1.5 | SQLite: engine SQLAlchemy, WAL mode, `foreign_keys=ON`, Alembic migrasi awal dengan tabel `app_meta` dan `settings` | `dprs.sqlite3` terbentuk saat migrasi |
| 1.5b | `core/ids.py` (generator UUIDv7 + validasi) dan `core/storage.py` (path resolver + tulis atomik), dengan unit test | Fondasi standar ID & storage |
| 1.6 | Endpoint `GET /api/v1/health` → status app, versi, status DB (query `SELECT 1`), lokasi data dir, **deteksi Tesseract** (versi & bahasa terpasang, bila tidak ada → `degraded`, bukan error) | JSON health |
| 1.6b | `GET /api/v1/system/info` (service, version, api_version, document_schema, instance_id, capabilities); error handler RFC 9457; `instance_id` dibuat saat migrasi pertama | Kontrak integrasi awal |
| 1.6c | Script ekspor OpenAPI ke `docs/openapi.json` | Kontrak API terdokumentasi |
| 1.7 | Frontend: Next.js 16 + TS (strict) + Tailwind, ESLint; halaman sederhana yang memanggil `/api/v1/health` dan menampilkan statusnya | `npm run dev` di `localhost:3000` |
| 1.8 | API client TypeScript bertipe untuk respons health | `src/lib/api.ts` |
| 1.9 | Script dev: menjalankan backend + frontend (`scripts/dev.ps1`, `scripts/dev.sh`) | 1 perintah untuk start |
| 1.10 | Test: pytest (config, DB, health), lint/typecheck frontend | Semua lulus |
| 1.11 | Dokumentasi: ARCHITECTURE, PROJECT_STATUS, DATABASE, API, DOCUMENT_STANDARD, INTEGRATION, README | docs terbarui |

### Kriteria penerimaan Milestone 1
1. Clone/salin repository yang bersih → ikuti README → backend dan frontend berjalan tanpa mengubah kode.
2. `GET http://127.0.0.1:8000/api/v1/health` mengembalikan `200` dengan `status`, `version`, `database: ok`, dan info Tesseract.
3. Jika Tesseract tidak terinstal, health menampilkan `degraded` dengan pesan yang jelas, aplikasi tetap jalan.
4. Halaman frontend menampilkan status backend; jika backend mati, tampil pesan "Backend tidak terhubung" (bukan layar error).
5. File SQLite dibuat di `DPRS_DATA_DIR`; migrasi Alembic dapat dijalankan ulang tanpa error (idempoten).
6. Tidak ada path absolut di kode; semua dapat diatur lewat `.env`.
7. Backend hanya listen di `127.0.0.1`.
8. `pytest` lulus; `npm run lint` dan `npm run typecheck` (tsc --noEmit) lulus.
9. `data/`, `.env`, `.venv`, `node_modules` tidak ter-commit.
10. `docs/PROJECT_STATUS.md` diperbarui dengan file yang dibuat, hasil test, dan langkah berikutnya.
11. `GET /api/v1/system/info` mengembalikan `api_version: "v1"`, `document_schema: "dprs.document/1"`, dan `instance_id` yang sama setelah restart.
12. Error API (mis. 404) berformat `application/problem+json`.
13. Generator UUIDv7 lulus test (format, versi 7, urutan waktu, unik pada 100.000 iterasi); path resolver menolak path traversal.
14. `docs/openapi.json` ada dan sesuai dengan endpoint yang berjalan.
15. Tidak ada kode, konfigurasi, atau dependensi yang merujuk ke DESKON.

### Di luar lingkup M1
UI modul (M2), scanning (M3), pemrosesan (M4+), skema tabel dokumen/job (dibuat di M3/M4 sesuai rancangan di ARCHITECTURE.md agar tidak membuat tabel kosong yang belum teruji).

## 8. Risiko teknis

| ID | Risiko | Dampak | Mitigasi |
|---|---|---|---|
| R-01 | **RAM habis saat render halaman.** Halaman A4 pada 300 DPI ≈ 2480×3508 px ≈ 26 MB (RGB) per halaman; ukuran besar (A3, 600 DPI) bisa >100 MB. Tesseract sendiri ±100–300 MB per proses. | Laptop hang / crash | Render **satu halaman per worker pada satu waktu**, langsung dibuang setelah OCR. Render grayscale (1/3 memori). DPI default 300, maksimal dibatasi (mis. 400). Batasi dimensi piksel maksimum. |
| R-02 | **Jumlah worker terlalu banyak.** | Swap, sistem lambat | Worker adaptif: `workers = min(setting_max, cpu_count-1, floor(RAM_tersedia_aman / estimasi_per_worker))`. Sebelum mengambil tugas baru, cek `psutil.virtual_memory().available`; jika di bawah ambang, tunda. `OMP_THREAD_LIMIT=1`. |
| R-03 | **Deteksi text layer keliru.** PDF punya text layer kosong, berisi sampah (hasil OCR jelek dari scanner), atau hanya header. | Teks hilang / salah | Heuristik per halaman: jumlah karakter bermakna, rasio karakter non-printable, cakupan gambar di halaman. Jika ragu → OCR. Simpan metode yang dipakai (`native`/`ocr`) per halaman agar dapat diaudit dan di-OCR paksa dari UI. |
| R-04 | **Kualitas OCR rendah** (scan miring, stempel, tabel, tulisan tangan). | Teks tidak akurat | Simpan confidence Tesseract per halaman; tandai halaman dengan confidence rendah untuk review. Preprocessing ringan (grayscale, deskew opsional). **Tidak mengarang teks**: halaman gagal ditandai jelas di Markdown. Tulisan tangan di luar kemampuan Tesseract. |
| R-05 | **Pemulihan pekerjaan.** Aplikasi/laptop mati saat batch berjalan. | Pekerjaan hilang / status menggantung | Status job & halaman di SQLite. Hasil per halaman disimpan segera (checkpoint). Saat startup, item berstatus `running` diubah menjadi `queued` (interrupted) lalu dilanjutkan dari halaman yang belum selesai. Penulisan file Markdown atomik (tulis ke file sementara lalu rename). |
| R-06 | **PDF besar (ratusan halaman / ratusan MB).** | Waktu lama, timeout | Pemrosesan streaming per halaman; progres per halaman; tidak ada timeout per dokumen, tetapi ada timeout per halaman OCR (mis. 120 detik) agar halaman macet tidak menahan batch. |
| R-07 | **PDF rusak/terenkripsi.** | Worker crash | Setiap dokumen dibungkus try/except; crash proses worker (segfault) terdeteksi oleh pool dan dokumen ditandai `failed` dengan alasan; batch tetap berjalan. Retry dengan batas jumlah. |
| R-08 | **SQLite terkunci** karena banyak penulis. | Error acak | Single-writer (proses utama), WAL mode, transaksi pendek. |
| R-09 | **Lisensi PyMuPDF (AGPL-3.0).** | Masalah hukum bila didistribusikan sebagai produk tertutup | Aman untuk internal. Jika didistribusikan: buka kode di bawah AGPL, beli lisensi komersial Artifex, atau ganti ke `pypdfium2` (Apache/BSD). Lapisan `processors/pdf` dibuat terisolasi agar penggantian mungkin. **Perlu konfirmasi Q-16.** |
| R-10 | **Instalasi Tesseract di Windows** (path, `ind.traineddata`). | Aplikasi tidak bisa OCR | Path Tesseract dapat diatur di Settings; health check memverifikasi versi dan bahasa; README berisi langkah instalasi. |
| R-11 | **Kebocoran data medis.** | Pelanggaran privasi | Bind `127.0.0.1`; tanpa API eksternal; telemetri Next.js dimatikan; log tanpa isi teks; data dir di luar repo; fixture test memakai PDF sintetis. |
| R-12 | **Path Windows** (karakter non-ASCII, path >260 karakter, beda drive). | File tidak terbaca | `pathlib` di semua tempat; simpan path relatif terhadap root input; uji dengan nama folder berspasi dan karakter khusus. |
| R-13 | **Browser tidak bisa memberi path folder lokal ke backend.** Aplikasi asli memakai unggah folder via browser. | UX berbeda dari aplikasi asli | Folder browser via API backend atau input path manual (tanpa menyalin 7.000+ file). Unggah via browser dapat ditambahkan nanti sebagai opsi untuk berkas sedikit. |
| R-14 | **Klasifikasi kata kunci tidak akurat** (judul dokumen beda antar RS, OCR salah baca). | Status lengkap/tidak lengkap keliru | Aturan dapat diedit per RS/layanan; tampilkan halaman dan kata kunci yang cocok sebagai bukti; koreksi manual (N/A, ubah jenis halaman) tersimpan. |
| R-15 | **Volume nyata besar** (video: 7.834 berkas, ~0,8–2 MB/berkas, ±6–15 GB). | Waktu proses berjam-jam | Prioritaskan teks native, OCR hanya halaman tanpa teks; sampling; proses dapat dijeda dan dilanjutkan. |
| R-16 | **Integrasi Telegram mengirim data ke luar.** | Kebocoran data | Tidak diimplementasikan tanpa persetujuan eksplisit; isi pesan agregat tanpa identitas pasien. |

## 9. Daftar asumsi yang perlu dikonfirmasi

| ID | Asumsi |
|---|---|
| A-01 | Pemilihan folder dilakukan via folder browser dari backend atau mengetik path, bukan upload file. |
| A-02 | Target OS utama Windows 10/11, tetap kompatibel macOS/Linux. |
| A-03 | PDF sumber direferensikan dari lokasi asli (tidak disalin), dan tidak pernah diubah. |
| A-04 | Next.js dipakai sebagai frontend client-side; semua logika di FastAPI. |
| A-05 | SQLAlchemy 2.0 + Alembic untuk ORM dan migrasi. |
| A-06 | Tanpa Celery/Redis; antrean di SQLite + multiprocessing. |
| A-07 | `uv` untuk Python, `npm` untuk Node. |
| A-08 | Bahasa OCR default `ind+eng`, DPI default 300. |
| A-09 | Bahasa UI: Indonesia. |
| A-10 | Single user tanpa login. |
| A-11 | ✅ Disetujui. Identitas dokumen berbasis konten: file sama = `document_id` sama; isi berubah = `document_id` baru (lihat DOCUMENT_STANDARD §1.2). |
| A-12 | Python 3.13+, UUIDv7 diimplementasikan sendiri (±15 baris) tanpa dependensi tambahan. |

## 10. Langkah berikutnya
1. ✅ Ruang lingkup replikasi diputuskan (Q-18).
2. Anda menjawab pertanyaan prioritas: Q-02 (spesifikasi laptop), Q-16 (distribusi/lisensi), Q-17 (lokasi kode), Q-19/Q-20 (contoh rekap dan daftar dokumen wajib), dan mengonfirmasi asumsi A-01…A-10.
3. Setelah disetujui, saya mulai Milestone 1.
