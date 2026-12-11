# DPRS — Architecture

Status: v0.8.1 (disetujui 2026-12-09; M1 diimplementasikan dengan DuckDB; keputusan pemeriksaan klaim ADR-40…50: ADR-40…49 disetujui 2026-12-10, penjabaran setelah review PR #3, ADR-50 dan keputusan Tahap 1 M3 disetujui 2026-12-11). Repo: github.com/glodyk/DPRS
Terakhir diperbarui: 2026-12-11

Dokumen ini mencatat keputusan arsitektur (ADR ringkas). Setiap perubahan arsitektur ditambahkan sebagai ADR baru dengan alasan; ADR lama tidak dihapus, hanya ditandai "digantikan oleh ADR-xx".

## 1. Konteks
DPRS adalah aplikasi web lokal single-user yang menjadi **workspace pemeriksaan administrasi berkas klaim** BPJS Kesehatan: pengajuan klaim per faskes dan periode, impor rekap, registrasi PDF dari folder lokal, ekstraksi teks (native/OCR), klasifikasi halaman, ekstraksi field terstruktur, pemeriksaan kelengkapan, konsistensi identitas, dan rekonsiliasi rekap, review petugas, serta laporan. Referensi fungsional: aplikasi "SIPEKA Klaim" (lihat `ANALISIS_AWAL.md` dan paparan SIPEKA KC Bima v8) dan tools ekstraksi user (`docs/references/OCR_REFERENCE_CONVERT_PY.md`).

DPRS **tidak** melakukan analisis medis, penilaian koding klinis, atau keputusan kelayakan/pembayaran klaim. Hasil DPRS adalah fakta, temuan, dan konfirmasi petugas atas hasil pemeriksaan DPRS (lihat §3.2).

## 2. Gambaran sistem

```
Browser DPRS (localhost:3000 dev / :8000 rilis)      DESKON (nanti, via API v1 yang sama)
   │  HTTP JSON + SSE (progres)
   ▼
FastAPI (127.0.0.1:8000) ── proses utama ───────────────┐
   │  /api/v1 ── baca (cursor) ──────────▶ DuckDB  dprs.duckdb   │
   │  tulis ──▶ DatabaseWriter (1 thread, antrean, commit kelompok)┘
   │
   └── JobManager ── ProcessPool (N worker OCR paralel) ── hasil ──▶ DatabaseWriter
                         │ processors/ (murni, tanpa DB)
                         ├─ pdf/      PyMuPDF: inspeksi, teks native, render halaman
                         ├─ ocr/      engine OCR (parameter ditetapkan via benchmark M5)
                         └─ markdown/ normalisasi + generator Markdown final (M7)
File system (DPRS_DATA_DIR): dprs.duckdb, documents/<document_id>/, backups/, snapshots/, exports/, temp/, logs/
PDF sumber: dibaca langsung dari folder input (read-only)
```

## 3. Keputusan arsitektur (ADR)

| ID | Keputusan | Alasan | Status |
|---|---|---|---|
| ADR-01 | Aplikasi web lokal, backend bind `127.0.0.1` | Data medis tidak terekspos ke jaringan; tanpa server cloud | Ditetapkan user |
| ADR-02 | Frontend Next.js 16 + TypeScript strict + Tailwind, sebagai client-side SPA; rilis via `output: "export"` disajikan FastAPI | Semua logika di Python; satu proses saat rilis; telemetri dimatikan | Usulan (A-04) |
| ADR-03 | Backend FastAPI + Pydantic v2 | Typed, async, OpenAPI otomatis untuk review | Ditetapkan user |
| ADR-04 | **DuckDB 2.0.1 (LTS) sebagai satu-satunya database**, file `dprs.duckdb`; akses via API Python DuckDB + repository bertipe (tanpa SQLAlchemy/Alembic) | Query/agregasi untuk rekap & analisis; familiar bagi user; lihat DUCKDB_EVALUATION.md | Direvisi 2026-12-09 (sebelumnya SQLite + SQLAlchemy/Alembic) |
| ADR-05 | **Satu thread penulis** (`DatabaseWriter`): semua tulis lewat antrean, dikomit berkelompok; worker OCR tetap paralel dan tidak menyentuh DB | DuckDB: konflik optimistik antar penulis, commit kecil mahal | Diterapkan M1 |
| ADR-06 | Job queue di database + `ProcessPoolExecutor`; tanpa Celery/Redis | Single-user; dependensi minimal; status persisten untuk recovery | Usulan (A-06) |
| ADR-07 | Worker berbasis proses, jumlah adaptif (CPU, RAM via `psutil`), `OMP_THREAD_LIMIT=1` | PyMuPDF tidak thread-safe; OCR CPU-bound | Usulan |
| ADR-08 | Unit kerja = halaman; checkpoint per halaman | Recovery, PDF campuran scan/digital, review per halaman | Usulan |
| ADR-09 | Identitas file = SHA-256 konten + path relatif | Tidak memproses ulang file yang sama; deteksi perubahan | Usulan |
| ADR-10 | PDF sumber read-only, direferensikan dari lokasi asli | Tidak menggandakan GB data; tidak ada risiko kehilangan | Usulan (A-03) |
| ADR-11 | Ekstraksi/OCR mengikuti referensi `convert.py` v4: native PyMuPDF lebih dulu, deteksi OCR per halaman (mode `auto/off/force`), OCR via PyMuPDF `get_textpage_ocr()` dengan folder `tessdata` yang sudah ada (diisi lewat `.env`, tanpa ubah PATH), `ind+eng`, DPI adaptif terhadap ukuran halaman (default 300, batas render 5000 px), sumber teks per halaman. OCR berjalan di proses worker dengan timeout per halaman. Tesseract CLI menjadi pembanding/fallback; parameter akhir ditetapkan lewat benchmark awal M5 (Extraction Engine; sebelumnya disebut M4) (ENVIRONMENT.md §4). Detail: `docs/references/OCR_REFERENCE_CONVERT_PY.md` (dibawa ke `main` lewat PR dokumentasi ini) | Tanpa Admin, tanpa PATH, memori terkendali; terbukti di skrip user | Direvisi 2026-12-10 (referensi convert.py v4). Asumsi: benchmark M5 tetap dijalankan |
| ADR-12 | Konfigurasi: default kode → `.env` → tabel `settings` (UI) | Tanpa path absolut; dapat diubah dari UI | Usulan |
| ADR-13 | Log tanpa isi teks dokumen/identitas pasien | Privasi data medis | Usulan |
| ADR-14 | Klasifikasi dokumen hanya berbasis aturan (folder, nama file, kata kunci); tanpa AI | Sesuai permintaan; deterministik dan dapat diaudit | Ditetapkan user |
| ADR-15 | `processors/pdf` diisolasi di balik antarmuka kecil | Memungkinkan ganti PyMuPDF (AGPL) ke pypdfium2 bila perlu distribusi | Usulan |
| ADR-16 | DPRS = layanan mandiri yang integration-ready untuk DESKON; repo, DB, storage terpisah; integrasi hanya via API | Isolasi eksperimen OCR; tanpa ketergantungan ke skema DESKON | Ditetapkan user |
| ADR-17 | API berversi `/api/v1`, error RFC 9457, OpenAPI diekspor ke `docs/openapi.json` | Kontrak stabil untuk DESKON; mudah direview | Usulan |
| ADR-18 | `document_id` = UUIDv7, dibuat sekali per konten (SHA-256) dan tidak pernah berubah | Standar terbuka, unik global, tanpa data pasien. Lihat DOCUMENT_STANDARD.md | Usulan (A-11) |
| ADR-19 | Standar metadata & Markdown berversi `dprs.document/1` | Kontrak data lintas sistem | Usulan |
| ADR-20 | Storage hasil dikunci per `document_id` (`data/documents/<document_id>/`), bukan per nama RS | Nama RS/folder bisa berubah; ID tidak. Akses dari luar hanya via API | Usulan |
| ADR-21 | `instance_id` (UUID) dibuat saat instalasi pertama, dilaporkan di `/system/info` | DESKON dapat membedakan beberapa instalasi DPRS | Usulan |
| ADR-22 | Auth, webhook, `external_ref` ditunda ke fase integrasi | Hindari kompleksitas sebelum diperlukan | Usulan |
| ADR-23 | Validasi konfigurasi menolak `DPRS_HOST` non-loopback | Mencegah data medis terekspos karena salah konfigurasi; dibuka ulang secara sadar di fase integrasi | Diterapkan M1 |
| ADR-24 | Frontend memakai font sistem (tanpa `next/font/google`); telemetri Next.js dimatikan di `predev`/`prebuild` | Build dan jalan offline, tanpa permintaan ke layanan eksternal | Diterapkan M1 |
| ADR-26 | Tanpa hak Administrator; memakai instalasi Tesseract yang ada via `.env`; tidak mengubah PATH global maupun project lama | Batasan laptop user (ENVIRONMENT.md) | Ditetapkan user |
| ADR-27 | Versi DuckDB dipatok tepat (`duckdb==2.0.1` + `uv.lock`); `memory_limit`/`threads` via env; ekstensi autoinstall/autoload dimatikan | Format file terikat versi; RAM untuk OCR; tanpa akses internet | Diterapkan M1 |
| ADR-28 | Migrasi SQL berurutan (`migrations/NNNN_*.sql`) dengan checksum, satu transaksi per migrasi, **backup otomatis** sebelum migrasi pada DB yang sudah berisi | DuckDB membatasi ALTER; migrasi dapat diaudit dan dipulihkan | Diterapkan M1 |
| ADR-30 | Frontend: route group `(app)` dengan satu AppShell; modul didefinisikan sekali di `config/navigation.ts`; `components/ui` (presentasional, tanpa API), `features/<modul>` (isi modul), `lib/api` (klien terpusat), logika berupa fungsi murni yang dites | Modular, mudah dikembangkan per milestone, tanpa duplikasi | Diterapkan M2 |
| ADR-31 | Status sistem dari satu `SystemStatusProvider` (polling `/health` 15 detik, pause saat tab tersembunyi); status tidak diketahui tidak pernah hijau; UI tidak menampilkan data atau proses fiktif (angka "—", empty state + milestone) | Status operasional harus jujur; beban backend kecil | Diterapkan M2 |
| ADR-32 | Ikon `lucide-react` (dibundel saat build); test frontend: Vitest untuk logika murni (di `check.ps1`), Playwright dengan API di-mock untuk smoke UI (CI) | Konsisten, offline; Playwright tidak dipasang di laptop user | Diterapkan M2 (keputusan user K3, K4) |
| ADR-29 | Snapshot konsisten (`POST /system/snapshots`, CLI saat aplikasi mati) ke file DuckDB atau Parquet | File DB terkunci selama DPRS berjalan | Diterapkan M1 |
| ADR-25 | `/health` tidak menampilkan path absolut data dir (hanya di log startup) | Konsisten dengan aturan "path absolut tidak keluar dari API" | Diterapkan M1 (menyimpang dari draf §7 tugas 1.6) |

### 3.1 ADR pemeriksaan klaim (ADR-40…49 disetujui user 2026-12-10; ADR-50 disetujui 2026-12-11)

Sumber: dokumen rancangan "DPRS — Rancangan Workspace Pemeriksaan Klaim" (draf diskusi 2026-12-10); ADR-50 dari review spesifikasi M3 (`M3_SPECIFICATION.md`, 2026-12-11). Keputusan di sini mengikat spesifikasi M3–M9 dan hanya dapat diubah lewat keputusan baru yang disetujui user. Nomor ADR-30…39 dicadangkan untuk keputusan frontend; ADR-30…32 (frontend M2) tercatat di tabel §3 di atas.

| ID | Keputusan | Alasan | Status |
|---|---|---|---|
| ADR-40 | **Relasi PDF, dokumen, dan SEP tidak dikunci (Q-27).** Satu PDF dapat berisi satu atau beberapa SEP, dan satu SEP dapat tersebar di beberapa PDF. Pengelompokan halaman menjadi dokumen dan episode dilakukan dari hasil klasifikasi dan identifikasi, dengan verifikasi petugas bila tidak meyakinkan | Variasi bundel antar faskes; nama file bukan bukti isi | Disetujui 2026-12-10 |
| ADR-41 | **Pengajuan susulan, koreksi, dan pengiriman ulang (Q-31)** dicatat sebagai pengajuan baru yang berelasi. Pengajuan lama tidak pernah ditimpa; riwayat dokumen, pemeriksaan, dan keputusan tetap utuh | Kebutuhan operasional; akuntabilitas | Disetujui 2026-12-10 |
| ADR-42 | **F-01 (opsi C): identitas pengajuan.** Pengajuan memiliki ID sendiri (UUIDv7) dengan atribut faskes, periode, **satu jenis klaim (RI atau RJ)**, jenis pengajuan (`initial`, `supplement`, `correction`, `resubmission`), dan siklus status (`draft`, `open`, `in_review`, `closed`). Relasi antar-pengajuan di tabel `submission_links (from, to, kind)`; satu pengajuan boleh punya lebih dari satu induk. RI dan RJ pada periode yang sama adalah dua pengajuan terpisah. Satu pengajuan boleh berisi banyak PDF dan banyak episode SEP. Jenis berkas diturunkan dari pengajuan; dugaan jenis yang berbeda (folder, rekap) menjadi temuan, tidak dipindahkan diam-diam | Rekap, validasi, rekonsiliasi, dan laporan tidak mencampur RI dan RJ | Disetujui 2026-12-10 |
| ADR-43 | **F-02 (opsi D): lima unit penyimpanan.** (1) file PDF (`documents`, SHA-256); (2) halaman (`pages`); (3) segmen dokumen (`document_segments`: rentang halaman berurutan dalam satu file yang membentuk satu dokumen logis dengan satu jenis); (4) episode pelayanan (`episodes`, No. SEP, lintas pengajuan); (5) berkas klaim (`claims`: satu episode dalam satu pengajuan). Segmen ditugaskan ke berkas lewat `segment_assignments` dengan asal (`file_name`, `content_identifier`, `inherited`, `manual`), keyakinan, dan status (`proposed`, `confirmed`, `unassigned`). Setiap halaman termasuk tepat satu segmen; setiap segmen punya paling banyak satu penugasan aktif; **riwayat penugasan tidak ditimpa** (perubahan = baris baru, baris lama dinonaktifkan). Kelengkapan dihitung per berkas dari segmen yang ditugaskan. Di M3, satu file = satu segmen dugaan, bukan klasifikasi final | Mendukung ketiga kasus ADR-40; segmen adalah satuan alami untuk checklist dan koreksi petugas | Disetujui 2026-12-10; lingkup "satu penugasan aktif" diperjelas ADR-50 (per pengajuan, 2026-12-11) |
| ADR-44 | **F-03 (opsi C): fakta, temuan, keputusan.** Fakta (halaman, klasifikasi, field) dan temuan (kelengkapan, identitas, rekonsiliasi, kualitas ekstraksi) ditulis mesin dan berversi per `run_id` (`is_current`); keputusan petugas (`review_decisions`) append-only dengan `supersedes`. Status akhir berkas **hanya** diturunkan dari keputusan; tanpa keputusan = "Belum dikonfirmasi". **Konfirmasi massal** diperbolehkan hanya untuk berkas bersih: (1) semua pemeriksaan wajib selesai, (2) tidak ada temuan terbuka yang perlu verifikasi manual, (3) identitas dan kelengkapan memenuhi kriteria, (4) tidak ada konflik atau ketidakpastian klasifikasi, (5) petugas melihat daftar berkas sebelum eksekusi. Kriteria bersih dihitung fungsi yang diuji; berkas yang berubah status antara pratinjau dan eksekusi ditolak; satu keputusan + satu audit event per berkas, dikelompokkan `bulk_action_id` | Aturan dapat diganti tanpa OCR ulang; hasil mesin tidak pernah menjadi keputusan | Disetujui 2026-12-10 |
| ADR-45 | **F-04 (opsi B): audit trail.** `audit_events` append-only mencatat peristiwa petugas dan sistem (pengajuan dibuat/ditutup, registrasi folder, impor rekap, run, perubahan versi aturan, keputusan, pemecahan/penggabungan segmen, konfirmasi massal, snapshot/backup, penghapusan retensi): waktu, aktor (profil petugas atau komponen + versi), aksi, jenis dan ID entitas, pengajuan, kode status sebelum/sesudah, ID keputusan/run, `bulk_action_id`. **Tanpa** nilai identitas pasien atau isi dokumen (No. SEP, No. RM, No. Kartu, NIK, nama, tanggal lahir, nama file, teks halaman). Perubahan nilai field dicatat sebagai kunci field + **HMAC-SHA256** nilai sebelum/sesudah dengan kunci per instalasi yang disimpan terpisah dari database dan di luar snapshot, beserta **ID versi kunci** | Tidak ada salinan identitas kedua; HMAC mencegah tebakan nilai pendek (mis. No. RM) dari hash | Disetujui 2026-12-10 |
| ADR-46 | **F-05 (opsi B): profil petugas lokal.** Tanpa autentikasi. Keputusan dan audit petugas dikaitkan ke `reviewer_profiles` (ID, nama tampilan, aktif). Profil wajib dipilih sebelum membuat keputusan; profil aktif tampil di header; pergantian profil diaudit; isian awal nama pengguna Windows (dapat diubah); profil yang sudah dipakai hanya dapat dinonaktifkan; keputusan menyimpan ID profil dan nama saat itu. Profil adalah **atribusi aktivitas, bukan autentikasi identitas**. Integrasi DESKON memetakan profil lewat API tanpa kredensial di DPRS | Single-user; jejak tetap bermakna bila laptop dipakai bergantian | Disetujui 2026-12-10 |
| ADR-47 | Aturan **klinis dan koding** (mis. tipe DM vs kode E10/E11, tanda vital saat pulang, rekonsiliasi obat dalam `berkas_klaim.check()`) **tidak** diimplementasikan di DPRS sampai batas tanggung jawab DPRS–DESKON disepakati (Q-25). DPRS menyediakan fakta (field, kandidat kode ICD berstatus `candidate`) lewat API | Di luar pemeriksaan administrasi; hindari duplikasi DESKON | Disetujui 2026-12-10 (prinsip 4) |
| ADR-48 | **Rekonsiliasi hanya pasangan yang setara secara definisi.** Tarif INA-CBG hanya dibandingkan dengan tarif INA-CBG; tarif RS dengan total billing (definisi dikonfirmasi saat M10). Tarif INA-CBG **tidak** dibandingkan dengan total billing. Setiap hasil menyimpan nilai sumber + rujukan, nilai pembanding + rujukan, selisih, aturan + versi, toleransi, dan status verifikasi | Perbandingan tidak setara menghasilkan temuan palsu | Disetujui 2026-12-10 (prinsip 5) |
| ADR-49 | **Aturan sebagai data berversi** (klasifikasi, kamus alias field, checklist, identitas, rekonsiliasi) per profil faskes, deterministik tanpa ML (melanjutkan ADR-14); setiap temuan mencatat versi aturan. Format penyimpanan ditetapkan sebelum M6 | Mendukung banyak format faskes; siklus PDCA tanpa mengubah hasil lama diam-diam | Arah disetujui 2026-12-10; detail di M6 |
| ADR-50 | **Penugasan segmen per pengajuan (memperjelas ADR-43).** Segmen melekat pada dokumen (konten), sedangkan satu dokumen dapat terdaftar di beberapa pengajuan (ADR-41). Karena itu `segment_assignments` membawa `submission_id` (wajib, termasuk untuk `unassigned`), dan "paling banyak satu penugasan aktif per segmen" pada ADR-43 berlaku **per kombinasi `segment_id` + `submission_id`**, bukan global. `claim_id` penugasan selalu berkas di pengajuan yang sama. Penugasan di satu pengajuan tidak pernah menggantikan atau mengubah keadaan penugasan di pengajuan lain, termasuk pengajuan `closed`. Rincian: DATABASE §2.10 | Tanpa ini, pengiriman ulang konten yang sama akan memindahkan penugasan aktif dari pengajuan lama (melanggar invarian 3) atau memaksa segmen diduplikasi per pengajuan (mengubah arti segmen) | Disetujui 2026-12-11 (OQ-07) |

ADR-13 (log tanpa isi dokumen/identitas) dipertegas oleh ADR-45 dan invarian 5: larangan berlaku untuk log, audit, pesan error API, nama file keluaran, dan teks yang dapat disalin.

### 3.2 Invarian lintas milestone (berlaku M3 dan seterusnya)
1. **Tiga lapisan tidak saling menimpa.** Mesin hanya menulis fakta dan temuan; hanya petugas yang menulis keputusan.
2. **Konfirmasi bukan persetujuan klaim.** Status akhir berbunyi "Hasil pemeriksaan dikonfirmasi". Tidak ada label, status, kolom laporan, atau field API yang bermakna disetujui, layak bayar, atau keputusan pembayaran. Keputusan substantif tetap pada proses dan kewenangan verifikasi klaim.
3. **Riwayat tidak dihapus.** Pengajuan tertutup, keputusan, penugasan segmen, dan audit event tidak diubah; perbaikan selalu berupa baris baru yang merujuk baris lama.
4. **Semua temuan dapat ditelusuri** ke halaman, segmen, field, atau baris rekap sumbernya, beserta versi aturan dan `run_id`.
5. **Tidak ada identitas pasien di luar tabel fakta dan keputusan** (log, audit, pesan error, nama file keluaran, teks yang dapat disalin).
6. **Dugaan tidak menjadi fakta.** Nilai dari nama file atau folder selalu membawa `origin` dan keyakinan rendah sampai dikonfirmasi isi atau petugas. Di M3, satu file = satu segmen dugaan.
7. **Data tetap lokal; integrasi DESKON hanya lewat API.** Aturan klinis dan koding tidak dibuat sampai batas DPRS–DESKON disepakati (ADR-47).

Penjabaran invarian (tidak mengubah keputusan, hanya merinci penerapannya):
- Invarian 1 dan 3: keputusan merujuk run dan temuan yang menjadi dasarnya; pemeriksaan ulang tidak membuat keputusan lama mengonfirmasi hasil baru (DATABASE §2.11). Riwayat penugasan segmen (keadaan) dibedakan dari riwayat keputusan (tindakan) dan saling merujuk lewat `decision_id` dan audit (DATABASE §2.10). Penugasan aktif dihitung per segmen per pengajuan (ADR-50), sehingga pengajuan baru tidak mengubah keadaan pengajuan lama.
- Invarian 3: riwayat konten pada satu path tidak hilang; isi yang berubah di path yang sama menjadi baris lokasi baru yang merujuk lokasi lama (`replaces_location_id`, DATABASE §2.7).
- Invarian 3: pengajuan `closed` tidak menerima perubahan, keputusan, penugasan segmen, atau hasil pemeriksaan baru; koreksi lewat pengajuan baru + `submission_links` (DATABASE §2.8).
- Invarian 5: nama file sumber diperlakukan sama dengan identitas pasien di luar UI lokal (§6.2). Nama file adalah atribut lokasi, bukan atribut dokumen (DATABASE §2.7).
- Invarian 6: episode tanpa SEP terkonfirmasi tidak dideduplikasi dari nama file atau dugaan OCR; penggabungan episode hanya lewat keputusan petugas yang diaudit (DATABASE §2.9).

Istilah: **pengajuan klaim** = `claim_submissions` (`/submissions`); **berkas klaim** = `claims` (`/claims`), yaitu berkas satu episode SEP di dalam satu pengajuan, **bukan** pengajuan itu sendiri. Daftar lengkap: DATABASE §2.2.

### 3.3 Lapisan data dan modul
```
Masukan   : claim_submissions ─ submission_links      recap_imports/recap_rows (M4)
            sources ─ documents ─ document_locations   episodes ─ claims
Fakta     : pages (M5) ─ page_classifications (M6) ─ document_segments ─ segment_assignments
            extracted_fields (M7)
Temuan    : findings · identity_checks · reconciliation_results (M8, billing M10)
Keputusan : reviewer_profiles ─ review_decisions ─ audit_events   (fondasi M3)
Keluaran  : laporan (M9) · administrasi BAST/BAKB (M11) · API v1 untuk DESKON
```
| Modul | Menulis | Tidak boleh |
|---|---|---|
| Document Input (M3) | pengajuan, run scan (`processing_runs`, `source_scans`), dokumen (konten), lokasi (nama file, dugaan, riwayat per path), episode/berkas dugaan, segmen dugaan; mencatat keputusan petugas atas penugasan segmen dan penggabungan episode | membaca isi PDF selain jumlah halaman (lewat `PdfInspector`); menyalin, mengubah, atau menghapus PDF; menulis `meta.json` |
| Recap (M4) | impor rekap, cakupan SEP | mengubah status kelengkapan |
| Extraction Engine (M5) | teks per halaman, metode, sinyal, status baca | mengenal jenis dokumen atau aturan klaim |
| Page Classification (M6) | klasifikasi per halaman, segmen, penugasan usulan | menyimpulkan lengkap/kurang |
| Structured Extraction (M7) | field + halaman sumber, Markdown, JSON | menyimpulkan benar/salah |
| Validation (M8) | temuan berversi | mengubah fakta atau keputusan |
| Review & Reporting (M9) | keputusan petugas, laporan | menimpa fakta atau temuan |

## 4. Alur pemrosesan
1. **Pengajuan & scan** (M3): user membuat atau memilih pengajuan (faskes, periode, satu jenis klaim; status awal `open`) → mengetik path folder input (tanpa folder browser di M3) → backend mencatat scan di `source_scans` dan menjalankannya di **satu worker scan lokal** (thread latar belakang dalam proses backend, satu scan berjalan pada satu waktu, scan lain antre); UI membaca kemajuan lewat polling → worker menelusuri rekursif (tanpa mengikuti symlink/junction, melewati file tersembunyi/sistem dan file > 500 MB) → setiap PDF di-hash SHA-256 dan dibaca jumlah halamannya lewat `PdfInspector` (batas waktu §4.2) → registrasi per batch lewat `DatabaseWriter`: konten (`documents`), lokasi (`document_locations`: path relatif, nama file, mtime; isi yang berubah di path sama = baris lokasi baru dengan `replaces_location_id`), kerangka halaman, satu segmen dugaan per file → dugaan faskes/jenis dari nama folder dan nomor SEP dari nama file disimpan **per lokasi** dengan `origin` (ADR-42, ADR-43, invarian 6) → episode dugaan dibuat tanpa deduplikasi otomatis selama SEP belum dikonfirmasi (DATABASE §2.9) dan penugasan usulan dibuat per segmen per pengajuan (ADR-50). Pengajuan `closed` menolak scan (DATABASE §2.8). Status dan pembatalan scan: DATABASE §2.13.
2. **Job** (M5): user memilih dokumen → `jobs` + `job_items` dibuat (`queued`).
3. **Worker** (per dokumen, halaman demi halaman): buka PDF → per halaman cek text layer (jumlah karakter bermakna, rasio sampah, cakupan gambar) → native atau render grayscale + Tesseract → kirim hasil halaman ke proses utama.
4. **Proses utama** menyimpan hasil halaman (checkpoint) → setelah semua halaman: validasi (jumlah halaman cocok) → status baca dokumen (`ok`/`partial`/`failed`). Di M5 keluaran berupa teks dan metadata per halaman; Markdown final dan `dprs.extraction/1` dibuat ulang dari tabel di M7, setelah klasifikasi M6.
5. **Recovery**: lihat §4.1.

### 4.1 Checkpoint & recovery (rancangan untuk M5 Extraction Engine, fondasinya di M1)
Tujuan: batch yang terputus (crash, laptop mati, aplikasi ditutup) **dilanjutkan tanpa mengulang dokumen dan halaman yang sudah selesai**.

**Sumber kebenaran berlapis**
1. **File halaman** `documents/<document_id>/pages/NNNN.txt` + `NNNN.json` (metode, alasan, confidence) ditulis atomik oleh proses utama segera setelah hasil diterima dari worker. Ini checkpoint utama, tahan crash tanpa menunggu commit DB.
2. **DuckDB** (`pages`, `job_items`, `jobs`) diperbarui lewat `DatabaseWriter` secara berkelompok (±1 detik atau per dokumen). Data yang sudah di-commit selamat dari crash karena WAL DuckDB direplay saat dibuka (diuji di M1).
3. **Status dokumen** `done` di-commit setelah semua file halaman ada dan tercatat. Markdown final tidak termasuk M5; di M7 Markdown dibuat ulang dari tabel sehingga tidak menjadi sumber kebenaran.

**Status**
- `jobs.status`: `queued → running → (paused) → done | cancelled | interrupted`
- `job_items.status`: `queued → processing → done | partial | failed`, dengan `attempts` dan `last_error`
- `pages.status`: `done | failed`, dengan `method`, `reason`, `attempts`

**Saat startup (recovery)**
1. `jobs.running` → `interrupted`; `job_items.processing` → `queued`.
2. Untuk tiap item yang di-requeue: rekonsiliasi file halaman di disk dengan tabel `pages` (file ada tetapi baris belum di-commit → baris dibuat dari `NNNN.json`). Halaman yang lengkap **dilewati**.
3. Verifikasi SHA-256 sumber (DOCUMENT_STANDARD §1.3c). Bila berubah → `SOURCE_CHANGED`, tidak dilanjutkan.
4. User melihat job "terputus" di Processing Center dan memilih **Lanjutkan** (default) atau batalkan.
5. Dokumen `done` tidak pernah diproses ulang kecuali diminta (`force`) atau pengaturan ekstraksi berubah.

**Kegagalan**
- Halaman gagal (timeout/error OCR) → retry dengan batas (default 2), lalu `failed`; dokumen menjadi `partial`; batch berlanjut.
- Worker crash (segfault engine) → pool membuat worker baru; dokumen yang sedang diproses kembali ke antrean dengan `attempts+1`.
- Penulisan DB gagal → task writer gagal sendiri, tidak membatalkan task lain (diuji di M1).

**Kriteria penerimaan M5 (diusulkan):** kill paksa proses di tengah batch → restart → batch lanjut, halaman yang sudah selesai tidak diproses ulang (diverifikasi dengan hitungan pemrosesan per halaman), dan hasil akhir identik dengan batch yang tidak terputus.

### 4.2 Pembacaan PDF di M3: `PdfInspector` dan batas waktu (keputusan OQ-03, 2026-12-11)
M3 hanya membaca **jumlah halaman** dan status keterbacaan PDF. Pembacaan dibungkus antarmuka `PdfInspector` di `processors/pdf`, dengan implementasi awal memakai `pypdf` (BSD-3, Python murni; versi dipatok tepat di `pyproject.toml`/`uv.lock` saat M3.4), sehingga M5 dapat menggantinya tanpa mengubah pemanggil.

| Aspek | Ketentuan |
|---|---|
| Pemeriksaan awal (tanpa pustaka PDF) | Ukuran ≤ 500 MB (lebih besar: dilewati, `files_skipped`); 5 byte pertama `%PDF-` (bukan: `read_error_code=not_pdf`) |
| **Soft timeout** (bawaan M3) | `PdfInspector` dijalankan di thread pembantu; worker scan menunggu paling lama `DPRS_PDF_INSPECT_TIMEOUT_S` (awal 30 detik). Bila terlewati, file dicatat `read_error_code=pdf_timeout`. Python tidak dapat menghentikan thread, sehingga thread itu tetap berjalan sampai selesai sendiri. Ini **bukan** hard timeout |
| Hasil terlambat | Setiap pemeriksaan membawa token sekali pakai. Worker hanya menerima hasil yang datang **sebelum** batas waktu; hasil yang datang setelahnya dibuang di thread pembantu dan **tidak pernah** sampai ke tugas writer, sehingga tidak ada nilai terlambat yang tertulis ke DB. Hanya scan berikutnya yang dapat memeriksa ulang file itu |
| Kapasitas thread tertinggal | `DPRS_PDF_INSPECT_MAX_STUCK` (awal 2) adalah batas jumlah thread pembantu yang **sedang aktif** setelah melewati batas waktu, bukan jumlah kegagalan kumulatif. Penghitung berlaku untuk seluruh proses (worker scan hanya satu). Thread yang akhirnya selesai, berhasil atau gagal, **melepaskan slotnya** dan hasilnya dibuang |
| Kapasitas penuh | Selama slot penuh, file berikutnya **tidak diperiksa**: dicatat `read_error_code=pdf_not_inspected` (bukan `pdf_corrupt`), tetap terdaftar dengan SHA-256 dan ukuran, dan scan melanjutkan penelusuran. Begitu slot kembali tersedia, file berikutnya diperiksa normal. Scan yang memiliki ≥ 1 file `pdf_not_inspected` berakhir `completed_with_errors` dengan `error_code=PDF_INSPECTOR_SATURATED`. Scan berikutnya memeriksa ulang file tersebut |
| **Hard timeout** (opsi) | Bila hard timeout diwajibkan (mis. temuan Windows acceptance), `PdfInspector` dijalankan di **proses terpisah** (`multiprocessing`, start method `spawn`, satu proses pembantu). Saat batas waktu: `terminate()`, tunggu ≤ 5 detik, lalu `kill()` bila masih hidup; `join()` agar tidak ada proses zombie; proses pembantu baru dibuat untuk file berikutnya. Proses pembantu juga dihentikan saat scan selesai, dibatalkan, dan saat backend berhenti. Test: proses pembantu yang menggantung dihentikan, tidak ada proses anak tersisa setelah scan dan setelah shutdown (`multiprocessing.active_children()` kosong). Dipilih lewat `DPRS_PDF_INSPECT_MODE=thread\|process` (bawaan `thread`). Proses pembantu hanya menerima path dan mengembalikan jumlah halaman + kode; tidak mengakses database |
| Hasil | Berhasil: `page_count`. Gagal: `page_count=null`, `read_status=pending` (status baca tetap milik M5), `read_error_code` ∈ `not_pdf`, `pdf_encrypted`, `pdf_corrupt`, `pdf_timeout`, `pdf_not_inspected`. Dokumen tanpa `page_count` tidak memiliki baris `pages` maupun segmen sampai jumlah halamannya diketahui |
| Privasi | Pesan exception pustaka PDF dan OS tidak pernah dicatat apa adanya; hanya kode di atas (§6.2) |

## 5. Storage lokal
```
DPRS_DATA_DIR/                      (default ./data, di luar git)
├── dprs.duckdb                     database (terkunci selama DPRS berjalan)
├── backups/                        salinan otomatis sebelum migrasi + backup manual
├── snapshots/<id>/                 snapshot untuk analisis di luar DPRS
├── documents/<document_id>/
│   ├── document.md                 Markdown final, mulai M7 (DOCUMENT_STANDARD §3)
│   ├── meta.json                   metadata (DOCUMENT_STANDARD §2; memuat nama file per lokasi, data lokal); tidak dibuat di M3 (metadata dibangun dari DB lewat API)
│   ├── extraction.json             `dprs.extraction/1`, mulai M7
│   └── pages/0001.txt …            teks per halaman (checkpoint M5)
├── exports/                        TXT / XLSX / CSV
├── keys/                           kunci HMAC audit per instalasi (berversi, di luar DB, snapshot, dan backup DB; §6.1; M3)
├── temp/                           dibersihkan saat startup
└── logs/
```
- Satu modul kecil `core/storage.py` adalah satu-satunya tempat yang menyusun path. Modul lain memanggil fungsi seperti `document_dir(document_id)`.
- Semua tulis bersifat atomik (file sementara lalu `os.replace`).
- PDF sumber tetap di folder asli (read-only). API menyajikannya via `GET /documents/{id}/file` setelah memverifikasi path berada di dalam `source` terdaftar **dan** isinya masih sama dengan konten terdaftar (verifikasi integritas, DOCUMENT_STANDARD §1.3e).
- Sistem lain (DESKON) **tidak** membaca folder ini langsung, hanya lewat API. Format Markdown & metadata: lihat `DOCUMENT_STANDARD.md`.

## 6. Keamanan & privasi
- Bind `127.0.0.1`; CORS hanya origin frontend lokal.
- Tanpa API eksternal; `NEXT_TELEMETRY_DISABLED=1`.
- `data/` di luar version control; fixture test sintetis.
- File PDF disajikan hanya dari folder input yang terdaftar (cegah path traversal) dan hanya bila SHA-256 file saat ini sama dengan `documents.sha256` (DOCUMENT_STANDARD §1.3e).
- Pengenal pasien (No. SEP, No. RM, No. Kartu, NIK, nama, tanggal lahir) dan nama file sumber tidak pernah masuk log, `audit_events`, pesan error API, nama file keluaran, atau ekspor (ADR-45, invarian 5). Rinciannya per kanal di §6.2.
- Profil petugas = atribusi, bukan autentikasi (ADR-46). DPRS tetap bind `127.0.0.1`; pembukaan ke jaringan hanya di fase integrasi dengan token (INTEGRATION.md).
- Rekomendasi: `DPRS_DATA_DIR` tidak diletakkan di folder yang disinkron ke cloud (mis. OneDrive), karena berisi database, teks halaman, dan kunci HMAC.

### 6.1 Kunci HMAC audit (ADR-45, rincian untuk M3)
**HMAC bukan enkripsi.** HMAC-SHA256 adalah fungsi satu arah berkunci: nilai asli tidak dapat dipulihkan dari HMAC, termasuk oleh DPRS sendiri. HMAC di `audit_events` hanya dipakai untuk memeriksa apakah suatu nilai berubah, atau sama dengan nilai yang sudah diketahui, dengan kunci versi yang sama. Nilai asli tetap hanya ada di tabel fakta dan keputusan. Siapa pun yang memegang database **dan** kuncinya dapat menguji tebakan nilai pendek (mis. No. RM), sehingga kunci diperlakukan sebagai rahasia.

| Aspek | Ketentuan |
|---|---|
| Pembuatan | Dibuat sekali saat DPRS M3 pertama kali berjalan dan belum ada kunci: 32 byte dari CSPRNG sistem operasi (`secrets.token_bytes(32)`), versi `1`. DPRS **tidak pernah** membuat ulang kunci secara diam-diam bila database sudah merujuk versi yang filenya hilang |
| Penyimpanan | `DPRS_DATA_DIR/keys/audit-hmac-v<versi>.key`, ditulis atomik, tidak diubah setelah dibuat. Tidak disimpan di database, `.env`, tabel `settings`, log, respons API, snapshot, maupun backup database. Database hanya menyimpan `audit_key_versions` (versi, status, waktu, dan **sidik**: HMAC-SHA256 kunci atas konstanta tetap) untuk mencocokkan kunci yang dipulihkan tanpa menyimpan kunci |
| Pembatasan akses | Linux/WSL: file `0600`, folder `0700`. Windows: folder data berada di profil user; DPRS membatasi ACL file kunci ke akun user yang menjalankan DPRS, tanpa hak Administrator. Penerapan (M3.2): DACL terproteksi (tanpa entri warisan) dengan satu entri akses penuh untuk SID akun yang menjalankan DPRS, dipasang lewat Win32 API (`SetNamedSecurityInfoW`) dari `app/core/key_permissions.py`, tanpa `icacls` dan tanpa Administrator (pemilik file selalu boleh mengubah DACL-nya). Folder `keys/` diberi DACL yang sama dengan pewarisan ke file baru, sehingga file sementara kunci sudah terbatas sebelum diisi. Pembatasan dipasang ulang setiap start. Diuji di CI `windows-latest`; konfirmasi di laptop user pada Windows acceptance (AC-36). Bila pembatasan gagal, health melaporkan `degraded` dengan code `AUDIT_KEY_PERMISSIONS` |
| Backup | `app.cli backup` dan snapshot **tidak** menyertakan kunci (diuji). Perintah terpisah `uv run python -m app.cli keys-backup <folder>` (M3.2) menyalin semua versi kunci ke subfolder baru `dprs-audit-keys-<waktu>/` di folder pilihan user, dengan izin terbatas dan `manifest.json` (versi + sidik, tanpa isi kunci). Folder tujuan harus absolut, sudah ada, dapat ditulisi, dan di luar `DPRS_DATA_DIR`. Hasilnya selalu salah satu dari tiga status, tertulis di `manifest.json` (`verification`, beserta `database_check` per versi) dan di konsol, dengan exit code berbeda: **`verified`** (exit 0): database dapat dibuka, setiap versi yang terdaftar ada dan sidiknya cocok, dan tidak ada file kunci yang tidak terdaftar. **`incomplete`** (exit 3): database dapat dibuka, tetapi ada versi yang hilang, sidik tidak cocok, atau file tidak terdaftar; yang ada tetap disalin dan ditandai, tetapi backup tidak boleh diandalkan. **`unverified`** (exit 4): backend (atau alat lain) sedang memegang database sehingga sidik tidak dapat dicocokkan; salinan hanya diperiksa ukurannya dan dibaca ulang, konsol menulis `TIDAK TERVERIFIKASI`, dan `verified_against_database=false`. Exit code bukan 0 dipilih untuk `unverified` agar script atau penjadwal tidak menganggapnya berhasil penuh; hentikan DPRS lalu ulangi untuk hasil `verified`. File kunci dengan ukuran salah tidak pernah disalin (exit 1); kegagalan database atau salinan yang tidak lolos baca-ulang tidak meninggalkan backup (exit 2). Folder ditulis sebagai `<nama>.partial` dan baru di-rename setelah semua salinan lolos dan manifest tertulis, sehingga backup yang terputus tidak terlihat seperti backup jadi. Bila izin folder tujuan tidak dapat dibatasi (mis. flashdisk FAT/exFAT), konsol memberi peringatan dan manifest mencatat `access_restricted_to_user=false`. Disarankan disimpan terpisah dari backup database, karena keduanya bersama-sama memungkinkan uji tebakan nilai |
| Restore | Hentikan DPRS → salin `audit-hmac-v<N>.key` dari folder backup kunci ke `DPRS_DATA_DIR/keys/` → start DPRS (izin dipasang ulang otomatis) → health `audit_key` harus `ok`. Saat start, DPRS mencocokkan sidik setiap versi yang dirujuk `audit_key_versions`. Bila kunci aktif hilang atau tidak cocok: health `degraded` (`AUDIT_KEY_MISSING` / `AUDIT_KEY_MISMATCH`); keputusan petugas, penutupan pengajuan, dan perubahan nilai yang menulis HMAC ditolak (`503 AUDIT_KEY_UNAVAILABLE`) sampai kunci dipulihkan atau user menyatakan kunci hilang. Registrasi folder dan scan tetap berjalan; audit event sistemnya tidak memuat HMAC (keputusan OQ-13, 2026-12-11) |
| Rotasi | Hanya atas tindakan eksplisit (CLI atau Settings), mis. bila kunci diduga bocor. Rotasi membuat versi baru (`active`); versi lama menjadi `retired` dan tetap disimpan untuk verifikasi. Event baru memakai versi baru; event lama **tidak** dihitung ulang (append-only). Rotasi dicatat sebagai audit event tanpa material kunci. Jadwal rotasi berkala belum ditetapkan |
| Kehilangan kunci | User menyatakannya lewat tindakan eksplisit → versi tersebut berstatus `lost`, versi baru dibuat, dan audit event dicatat. Event lama tetap utuh dan tetap menunjukkan `hmac_key_version`-nya; yang hilang hanya kemampuan membandingkan nilai HMAC versi itu. Tidak ada upaya memulihkan nilai asli |
| Pembuatan pertama dan pemulihan (M3.2) | Urutan di `app/services/audit_key.py`: (1) file sementara sisa `.audit-hmac-*.tmp` dihapus; (2) kunci ditulis ke file sementara lalu di-rename atomik menjadi `audit-hmac-v1.key` (tidak pernah menimpa file yang sudah ada); (3) sidik didaftarkan lewat `DatabaseWriter` dalam satu transaksi bersama audit event `audit_key.registered`. Gagal di (1)–(2): belum ada kunci maupun baris DB, sehingga start berikutnya membuat kunci baru (belum ada audit yang memakainya). Gagal di antara (2) dan (3), atau (3) gagal: file ada tanpa baris DB; start berikutnya **mendaftarkan file itu**, bukan membuat kunci baru. File kunci tanpa baris DB yang ukurannya salah tidak diganti; health `AUDIT_KEY_MISSING` sampai user memutuskan. Setelah `audit_key_versions` berisi baris, DPRS tidak pernah lagi membuat kunci otomatis. Kegagalan kunci tidak menghentikan startup; dilaporkan lewat health. Sidik = HMAC-SHA256(kunci, `dprs.audit-key.fingerprint/1`) |
| Identifikasi versi | Setiap baris `audit_events` yang memiliki HMAC wajib membawa `hmac_key_version`, sehingga audit lama selalu dapat dikenali versi kuncinya setelah rotasi atau kehilangan |

### 6.2 Kanal tampilan dan larangan kebocoran
UI lokal dipakai petugas untuk bekerja, sehingga boleh menampilkan data yang diperlukan secara operasional. Kanal lain tidak boleh memuat data identitas atau nama file.

| Data | UI lokal (lewat API lokal `127.0.0.1`) | Log aplikasi dan log akses | `audit_events` | Pesan error API | Nama file keluaran | Ekspor laporan (M9) | Snapshot / backup DB |
|---|---|---|---|---|---|---|---|
| Nama file sumber, path relatif | Ya, sesuai kebutuhan operasional (daftar file, detail dokumen, pencarian) | Tidak | Tidak | Tidak | Tidak | Tidak | Ya (salinan DB lokal, data sensitif) |
| Path absolut folder sumber | Hanya saat user memasukkannya di form registrasi; API tidak pernah mengembalikannya | Hanya log startup untuk data dir (ADR-25) | Tidak | Tidak | Tidak | Tidak | Ya (tabel `sources`) |
| Identitas pasien (No. SEP, No. RM, No. Kartu, NIK, nama, tanggal lahir) | Ya (halaman, field, rekap, penugasan) | Tidak | Tidak (hanya HMAC + kunci field) | Tidak | Tidak | Tidak | Ya |
| Teks halaman, Markdown, `dprs.extraction/1` | Ya | Tidak | Tidak | Tidak | Tidak | Tidak | Ya (file di `documents/` tidak ikut snapshot DB) |
| Alasan bebas petugas | Ya | Tidak | Tidak (dirujuk lewat `decision_id`) | Tidak | Tidak | Ditentukan di M9 | Ya |
| UUID, kode status, kode aksi, hitungan | Ya | Ya | Ya | Ya | Ya | Ya | Ya |

Aturan pelengkap:
- Log akses mencatat **templat** path tanpa query string, karena parameter seperti `q` dapat berisi nama file atau No. SEP. Isi body permintaan tidak pernah dicatat. Diterapkan di M3.2 (`app/api/access_log.py`, logger `app.access`, format `METHOD /api/v1/… STATUS DURASIms`; rute yang tidak cocok dicatat `<unmatched>`). Log akses uvicorn dan log URL pustaka klien HTTP tetap di level WARNING.
- Traceback di log ditulis **tanpa pesan exception** (`app/core/logging.py`, `RedactingFormatter`): pesan OS memuat path dan nama file, pesan constraint DuckDB memuat nilai kunci. Yang dicatat hanya kelas exception dan lokasi kode, kecuali exception DPRS sendiri (`DPRSError`, `DatabaseError`) yang pesannya templat tetap. Untuk logger modul yang menangani file sumber (scan, dokumen, processor, repository lokasi) traceback dipotong menjadi nama kelas saja. `DatabaseOpenError` tidak lagi menyalin teks DuckDB. Diuji dengan penanda sintetis di nama file, query string, dan pesan exception.
- Pesan error menyebut ID (mis. `document_id`, `location_id`) dan kode, bukan nama file atau nilai identitas.
- Pesan error database di konsol (CLI, `python -m app`) dan saat startup memakai teks tetap DPRS: tanpa path file database dan tanpa pesan mentah DuckDB/OS, hanya kelas error (`DatabaseOpenError`). Pesan lock menyebut program pemegang hanya dengan nama file dan PID (mis. `python.exe (PID 8952)`), bukan path lengkapnya. Diuji dengan folder data yang namanya memuat penanda sintetis (`test_database_error_text.py`).
- Ekspor laporan (M9) tidak memuat identitas pasien atau nama file sumber. Bila laporan verifikasi kelak membutuhkan kolom identitas (mis. No. SEP), itu keputusan baru yang diajukan ke user di Tahap 1 M9 (Q-35); sampai diputuskan, larangan ini berlaku.
- Data yang dikirim ke DESKON pada fase integrasi ditetapkan bersama Q-25; nama file sumber tidak termasuk secara default.

## 7. Riwayat perubahan
| Tanggal | Perubahan | Alasan |
|---|---|---|
| 2026-12-09 | Draf awal | Inisiasi proyek |
| 2026-12-11 | v0.7: ADR-50 (penugasan segmen per pengajuan); §4 alur scan dengan worker lokal, `source_scans`, riwayat lokasi per path; §4.2 `PdfInspector` dengan soft timeout (bawaan) dan hard timeout lewat isolasi proses (opsi); §5 `meta.json` tidak dibuat di M3 dan verifikasi integritas saat menyajikan PDF; §3.3 modul Document Input. ADR-40…49 tidak berubah | Keputusan user atas open questions spesifikasi M3 (OQ-01…OQ-23); setelah review PR #4: kapasitas thread tertinggal = thread aktif dengan pelepasan slot, hasil terlambat tidak ditulis, `pdf_not_inspected` saat kapasitas penuh, penghentian dan pembersihan proses pada mode `process` |
| 2026-12-10 | v0.6 setelah review PR #3: penjabaran invarian (§3.2), istilah pengajuan vs berkas klaim, alur scan menyimpan nama file per lokasi (§4), Markdown final dan JSON di M7 (bukan M5) (§2, §4, §4.1, §5), kunci HMAC: pembuatan, akses, backup/restore, rotasi, kehilangan (§6.1), matriks privasi per kanal (§6.2). ADR-40…49 tidak berubah | Review user atas PR #3 |
| 2026-12-10 | §1 diperbarui (workspace pemeriksaan klaim); §3.1 ADR-40…49 (Q-27, Q-31, F-01…F-05, batas klinis/koding, rekonsiliasi setara, aturan berversi); §3.2 tujuh invarian; §3.3 lapisan data; penomoran milestone mengikuti roadmap sementara (Extraction Engine = M5) | Keputusan user 2026-12-10 setelah gap analysis SIPEKA dan evaluasi tools ekstraksi |
| 2026-12-09 | ADR-04/05 direvisi: DuckDB menggantikan SQLite; ADR-27…29 | Keputusan user setelah evaluasi DuckDB |
| 2026-12-10 | ADR-30…32: arsitektur frontend M2 | Rencana M2 Tahap 1 disetujui user |
| 2026-12-10 | ADR-11 direvisi: referensi OCR utama `convert.py` v4 (PyMuPDF `get_textpage_ocr`, tessdata via `.env`, DPI adaptif) | Koreksi referensi oleh user |
| 2026-12-09 | ADR-11 direvisi (engine via benchmark), ADR-26 (lingkungan tanpa Admin) | Keputusan user |
| 2026-12-09 | ADR-23…25 dari implementasi M1 | Temuan saat implementasi |
| 2026-12-09 | ADR-16…22: integration-ready untuk DESKON, API v1, UUIDv7, storage per document_id | Arahan user tentang ekosistem DESKON |
| 2026-12-11 | v0.8.1 (review PR #5): §6.1 status verifikasi `keys-backup` (`verified`/`incomplete`/`unverified`, exit 0/3/4, folder `.partial`); §6.2 pesan error database dan lock tanpa path | Review PR #5; keputusan ADR-45 tidak berubah |
| 2026-12-11 | v0.8 (M3.2): §6.1 penerapan kunci audit (DACL Windows lewat Win32 API, urutan pembuatan dan pemulihan, `keys-backup`, prosedur restore); §6.2 log akses templat route dan redaksi pesan exception | Implementasi slice M3.2; keputusan ADR-45 tidak berubah |
