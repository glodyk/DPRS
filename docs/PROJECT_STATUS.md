# DPRS — Project Status

Terakhir diperbarui: 2026-12-11

## Status saat ini
**Fase: Milestone 3 — slice M3.2 (fondasi skema dan audit) dalam review, PR #5.** Spesifikasi M3 v0.2 dan ADR-50 di-merge (PR #4, `bd8eeb8`). M3.2 belum diterima: menunggu review, CI 6/6, dan Windows acceptance M3.2-W1…W9 di laptop user. Slice M3.3–M3.7 belum dimulai. Milestone 2 — UI Skeleton diterima (Windows acceptance W1–W8 PASS, diuji user pada commit `5778bba`, 2026-12-10; CI 6/6 PASS; PR #2 di-merge ke `main`, `7d87eba`). PR #3 (dokumentasi arsitektur) di-merge ke `main` (`bdff04e`). **Tahap 1 M3 — Claim Submission & Document Input:** spesifikasi teknis direview user dan open questions OQ-01…OQ-23 diputuskan 2026-12-11 (ADR-50); dokumen acuan direvisi lewat PR dokumentasi tersendiri. Implementasi M3.2 belum dimulai dan menunggu review PR itu. M1 diterima 2026-12-10 (W1–W14 PASS) dan di-merge ke `main` (`6bcd51e`).

## Milestone
| # | Milestone | Status | Kriteria penerimaan |
|---|---|---|---|
| 0 | Analisis & rancangan | ✅ Disetujui | `ANALISIS_AWAL.md`, `ARCHITECTURE.md`, `DATABASE.md` disetujui |
| 1 | Project Foundation | ✅ Diterima 2026-12-10 (Windows W1–W14 PASS) | Kriteria 1–19 di laporan M1 |
| 2 | UI Skeleton | ✅ Diterima 2026-12-10 (Windows W1–W8 PASS pada `5778bba`; PR #2 di-merge ke `main`, `7d87eba`) | 12 kriteria dari user (2026-12-10): 7 modul dapat dinavigasi, status dari API aktual, empty/error state, **tanpa data atau proses fiktif**, lint/typecheck/build lulus, backend M1 tidak berubah |
| 3 | Claim Submission & Document Input | 🟡 M3.1 spesifikasi di-merge (PR #4); M3.2 fondasi skema dan audit dalam review (PR #5); M3.3–M3.7 belum dimulai | Pengajuan (satu jenis klaim, susulan/koreksi/kirim ulang + `submission_links`, `closed` menolak perubahan), registrasi PDF (konten + lokasi dengan nama file), episode/berkas dugaan tanpa deduplikasi otomatis, satu segmen dugaan per file, profil petugas, keputusan penugasan/penggabungan episode, `audit_events`, kunci HMAC (pembuatan, akses, backup/restore, rotasi) (ADR-40…46) |
| 4 | Recap Import & Coverage | ⚪ | Impor TXT/XLSX e-Klaim berversi, penggabungan, cakupan SEP (luar rekap, rekap tanpa berkas). Menunggu contoh format (Q-19) |
| 5 | Extraction Engine | ⚪ | Native/OCR per halaman (referensi `convert.py` v4), sinyal OCR, antrean, worker adaptif, retry, recovery setelah kill proses, benchmark |
| 6 | Page Classification | ⚪ | Jenis per halaman + keyakinan + bukti, halaman lanjutan, `unknown`, segmentasi, aturan berversi per profil faskes, koreksi petugas |
| 7 | Structured Extraction | ⚪ | Field + halaman sumber (SEP, INA-CBG P0; resume, penunjang P1), semua kemunculan identitas, kandidat ICD, Markdown + `dprs.extraction/1` |
| 8 | Validation | ⚪ | Kelengkapan (checklist berversi), identitas (5 hasil), rekonsiliasi dasar rekap vs INA-CBG, fungsi kriteria "bersih" |
| 9 | Review Workspace & Reporting (**MVP**) | ⚪ | Keputusan petugas, konfirmasi massal dengan 5 pengaman, laporan Excel/CSV/TXT, Dashboard tiga dimensi status |
| 10 | Cost Reconciliation | ⚪ P1 | Billing per profil faskes; hanya komponen yang setara secara definisi (ADR-48) |
| 11 | Claim Administration Tracking | ⚪ P1 | BAST, BAKB, Tolak, Pengembalian, batas waktu, peringatan di layar; tanpa kanal kirim keluar |
| 12 | Monitoring & Integration | ⚪ P2 | PDCA, uji petik, DESKON fase 1 via API, cakupan FKTP bila disetujui |

Roadmap M3–M12 adalah **roadmap sementara** (arah disetujui user 2026-12-10; MVP di M9). Roadmap ini menggantikan M3–M9 lama: Input Manager → M3; Processing Engine → M5; Markdown Engine → M7; Document Classifier (M5b) → M6 + M8; Document Review dan Reporting → M9; Rekap Matching → M4 + M8 + M10; Pengingat → M11 (Telegram tidak diadopsi).

## Keputusan arsitektur pemeriksaan klaim (ADR-40…49 disetujui 2026-12-10; ADR-50 disetujui 2026-12-11)
Detail dan alasan: `ARCHITECTURE.md` §3.1–§3.3; entitas: `DATABASE.md` §2; kontrak data: `DOCUMENT_STANDARD.md`.

| ID | Keputusan | ADR |
|---|---|---|
| Q-27 | Tidak ada asumsi satu PDF = satu SEP | ADR-40 |
| Q-31 | Susulan, koreksi, kirim ulang = pengajuan baru yang berelasi; tidak menimpa | ADR-41 |
| F-01 (C) | Pengajuan ber-ID sendiri, satu jenis klaim (RI/RJ), `submission_links` | ADR-42 |
| F-02 (D) | Lima unit: file, halaman, segmen, episode SEP, berkas per pengajuan; `segment_assignments` berstatus usulan/dikonfirmasi/belum ditugaskan dengan riwayat | ADR-43 |
| F-03 (C) | Fakta, temuan berversi, keputusan append-only; konfirmasi massal dengan 5 pengaman | ADR-44 |
| F-04 (B) | Audit append-only tanpa nilai identitas; HMAC-SHA256 berkunci per instalasi dengan versi kunci | ADR-45 |
| F-05 (B) | Profil petugas lokal sebagai atribusi, bukan autentikasi | ADR-46 |
| Prinsip 4 | Aturan klinis/koding tidak di DPRS sampai batas DESKON disepakati | ADR-47 |
| Prinsip 5 | Rekonsiliasi hanya pasangan yang setara; tarif INA-CBG ≠ total billing | ADR-48 |
| OQ-07 (2026-12-11) | Penugasan segmen per pengajuan: `segment_assignments.submission_id` wajib, satu penugasan aktif per (`segment_id`, `submission_id`) | ADR-50 |

Tujuh invarian lintas milestone: `ARCHITECTURE.md` §3.2.

Fondasi M3 vs fitur berikutnya:
- **M3 (fondasi):** menyiapkan **model data dan kontrak minimal** yang dibutuhkan, bukan mengimplementasikan fungsi M4–M9 sekaligus. Isi: tabel `DATABASE.md` §2.3, aturan append-only (§2.5), nama file per lokasi (§2.7), pengajuan tertutup (§2.8), episode tanpa deduplikasi otomatis (§2.9), keterkaitan penugasan–keputusan–audit (§2.10), kunci HMAC (ARCHITECTURE §6.1), pemilihan profil, dan keputusan M3 (`assign`/`confirm` penugasan segmen, `merge` episode). Kolom yang baru dipakai milestone berikutnya boleh dibuat nullable atau ditambah lewat migrasi saat milestone itu.
- **M4–M9 (fitur):** impor rekap (M4), teks halaman (M5), klasifikasi (M6), field + Markdown final + `dprs.extraction/1` (M7), temuan (M8), konfirmasi berkas dan laporan (M9). Tabel §2.4 dibuat pada milestone masing-masing tanpa mengubah arti tabel inti M3. Ketersediaan data per milestone untuk DESKON: INTEGRATION.md.

## Keputusan Tahap 1 M3 (2026-12-11)
Sumber: review user atas spesifikasi teknis M3. Rincian: `M3_SPECIFICATION.md` §14; penerapan di ARCHITECTURE (ADR-50, §4, §4.2), DATABASE (§2.3, §2.7, §2.10, §2.13, §2.14), API, DOCUMENT_STANDARD.

| OQ | Keputusan |
|---|---|
| OQ-01 | Scan oleh worker lokal (satu thread latar belakang dalam satu proses backend) + `source_scans` + polling |
| OQ-02 | `processing_runs` dimajukan ke M3 |
| OQ-03 | `pypdf` di balik abstraksi `PdfInspector`; batas waktu di thread adalah soft timeout; hard timeout lewat isolasi proses bila diwajibkan |
| OQ-04 | Profil terpilih disimpan server-side di `settings` |
| OQ-05 | Tidak ada `/fs/browse` di M3; path folder diketik |
| OQ-06 | Pengajuan dibuat `open`, otomatis `in_review` pada keputusan pertama, `closed` terminal |
| OQ-07 | Arah A dengan `submission_id` wajib di `segment_assignments`; penugasan aktif per `segment_id` + `submission_id` (ADR-50) |
| OQ-08 | Segmen tanpa dugaan SEP mendapat penugasan `unassigned` dari mesin |
| OQ-09 | Riwayat lokasi per path lewat baris baru + `replaces_location_id` |
| OQ-10 | PDF tak terbaca: `read_status=pending` + `read_error_code` |
| OQ-11 | Saran gabung episode, tanpa penggabungan otomatis |
| OQ-12 | Nama file dengan beberapa dugaan SEP: peringatan, tidak dipilih otomatis |
| OQ-13 | Kunci audit tidak tersedia menolak keputusan dan penutupan, tidak menghentikan scan |
| OQ-14 | `folder_name` termasuk `sep_origin` |
| OQ-15 | Dokumentasi mengikuti format URN problem M1 (`urn:dprs:problem:<code-kebab>`) |
| OQ-16 | Tanpa `Idempotency-Key` di M3; pengiriman ganda dicegah di UI |
| OQ-17 | Nama profil boleh diubah dengan audit; nama faskes tidak diubah di M3 |
| OQ-18 | Alasan pindah/lepas penugasan opsional |
| OQ-19 | Pola nomor SEP dan nama folder **menunggu contoh sintetis dari user**; tidak ada pola yang dikarang |
| OQ-20 | Lewati file tersembunyi/sistem, maksimum 500 MB per file, tidak mengikuti symlink/junction |
| E-24 (review PR #4) | Sumber bersarang dalam satu pengajuan ditolak (`SOURCE_PATH_INVALID`, `overlaps_existing`); sumber yang sama di pengajuan berbeda diperbolehkan |
| OQ-21 | Pembatalan penggabungan episode = keputusan baru yang diaudit |
| OQ-22 | `meta.json` tidak dibuat di M3 |
| OQ-23 | Target awal NFR-04 disetujui, diverifikasi di Windows acceptance |

## Keputusan yang menunggu user
- Q-25 (data dan fungsi yang sudah ada di DESKON: verifikasi klinis/koding, BAST/BAKB), Q-02 (spesifikasi laptop), Q-16 (lisensi bila didistribusikan)
- Q-19 (contoh struktur rekap e-Klaim TXT/XLSX sintetis, kolom tarif RS dan Top Up) — prasyarat M4; Q-20 (daftar dokumen wajib per jenis klaim) — prasyarat M8
- Q-35 (baru, untuk Tahap 1 M9): apakah ekspor laporan verifikasi membutuhkan kolom identitas seperti No. SEP. Sampai diputuskan, ekspor tidak memuat identitas pasien atau nama file sumber (ARCHITECTURE §6.2)
- Q-26 (cakupan FKTP/Apotek/Optik), Q-28 (aturan BAKB dan batas BA: hari kalender/kerja), Q-29 (cek "resume tanpa ICD" administratif atau medis), Q-30 (target performa dan akurasi), Q-33 (jumlah format faskes), Q-34 (keseragaman cetakan INA-CBG)
- OQ-19 (Tahap 1 M3): contoh sintetis format nomor SEP dan konvensi nama folder (faskes, RI/RJ) — prasyarat slice M3.5
- Dijawab 2026-12-10: Q-27 (ADR-40), Q-31 (ADR-41). Dijawab 2026-12-11: OQ-01…OQ-23 kecuali OQ-19 (ADR-50); Q-30 sebagian (target awal scan NFR-04)
- Asumsi A-01…A-10
- Lisensi PyMuPDF bila didistribusikan — Q-16

## Laporan M3.2 — Fondasi skema dan audit (2026-12-11, PR #5)
Basis: `main` `bd8eeb8` (merge PR #4). Branch `milestone-3-2-foundation`. Tidak ada endpoint, scanner, pemrosesan PDF, parser SEP, keputusan petugas, atau UI M3 di slice ini.

### Ringkasan implementasi
- **Migrasi 0002** (`backend/migrations/0002_claim_submission_foundation.sql`): 19 tabel M3 dengan PK/FK/UNIQUE/CHECK/index; tabel M1 tidak berubah; backup `before-0002` otomatis. Nama kolom final: DATABASE §2.3.
- **Spike DuckDB 2.0.1** (`tests/integration/test_duckdb_spikes.py`, hasil DATABASE §2.15): UPDATE kolom tanpa index aman; UNIQUE menerima banyak NULL dan tidak mencegah baris awal ganda (invarian dijaga writer); FK komposit nullable bekerja dan dideklarasikan. Setelah review: FK self-reference untuk rantai riwayat membuat kedua format snapshot gagal, sehingga tidak dipakai (rujukan ditegakkan repository + `broken_references()`); FK komposit `source_scans` → `sources` dideklarasikan.
- **Aturan tulis**: `@writer_only` (fungsi repository menolak berjalan di luar tugas `DatabaseWriter`), `app/repositories/m3_write_rules.py`, test statis + test negatif (AC-32).
- **Repository fondasi**: `audit.py`, `locations.py` (satu rantai dan satu lokasi terkini per path), `assignments.py` (satu penugasan aktif per segmen + pengajuan, ADR-50).
- **Error M3**: 14 kelas di `app/core/errors.py`, templat tetap, URN M1.
- **Kunci audit**: `keys/audit-hmac-v1.key` (32 byte, `secrets`), tulis atomik, `0600`/`0700` atau DACL Windows khusus user, sidik di `audit_key_versions`, tidak pernah dibuat ulang setelah terdaftar, pemulihan di setiap titik gagal; komponen health `audit_key`.
- **CLI** `app.cli keys-backup <folder>` dengan status `verified` (exit 0), `incomplete` (exit 3), `unverified` saat backend berjalan (exit 4); prosedur restore di ARCHITECTURE §6.1.
- **Pesan error database** di CLI, `python -m app`, dan startup tanpa path dan tanpa pesan mentah DuckDB; pemegang lock hanya nama program + PID.
- **Logging**: log akses templat route (`app.access`), traceback tanpa pesan exception, kelas saja untuk modul file sumber.
- **Temuan CI Windows**: DuckDB tidak dapat mengembalikan `TIMESTAMPTZ` ke Python di Windows tanpa paket `tzdata` (Windows tidak punya basis data zona waktu IANA). Ditambahkan `tzdata` ke dependensi + test regresi. Ini akan muncul di laptop user (zona `Asia/Jakarta`) pada setiap query bertanggal.
- **Frontend** (kecil): tipe `audit_key` dan satu baris keterangan di indikator Aplikasi bila kunci bermasalah.

### Kriteria penerimaan M3.2
| AC | Bukti otomatis (Linux + CI) | Windows (user) |
|---|---|---|
| AC-01 Migrasi 0002, 19 tabel, backup, `instance_id` tetap | `test_migration_0002.py` (DB kosong, DB M1 berisi data, idempoten, gagal → rollback, checksum, versi lebih baru, constraint) | M3.2-W3 |
| AC-02 Satu kunci 32 byte, sidik versi 1, kunci tidak di DB/log/snapshot/backup | `test_audit_key.py` | M3.2-W4 |
| AC-32 Test statis menolak UPDATE/DELETE terlarang | `test_write_rules.py` (aturan + 9 test negatif) | – |
| AC-36 ACL kunci Windows tanpa Administrator | `test_windows_acl_*` di CI `windows-latest` (runner berhak admin, sehingga belum membuktikan "tanpa Admin") | M3.2-W5 |

### Windows acceptance M3.2 (dijalankan user, belum dijalankan)
Memakai **salinan** folder data, karena file migrasi 0002 masih dapat berubah sampai PR di-merge. Semua perintah di PowerShell dari folder repo, dalam satu jendela PowerShell.

| # | Langkah | PASS bila | Hasil |
|---|---|---|---|
| M3.2-W1 | `git fetch origin; git checkout milestone-3-2-foundation; cd backend; uv sync; cd ..` | Tanpa error dan tanpa UAC; `tzdata` terpasang di `.venv` | ⚪ |
| M3.2-W2 | `powershell -ExecutionPolicy Bypass -File scripts\check.ps1` | `ALL CHECKS PASSED` (pytest termasuk test ACL Windows) | ⚪ |
| M3.2-W3 | Hentikan DPRS (`scripts\stop.ps1`). `Copy-Item data data-m32 -Recurse`; `$env:DPRS_DATA_DIR = "$PWD\data-m32"`; `cd backend; uv run python -m app.cli info; cd ..` (catat `instance_id`); `scripts\dev.ps1`; setelah backend siap hentikan lagi; `cd backend; uv run python -m app.cli info; cd ..` | Sebelum: `schema_version : 1`; sesudah: `schema_version : 2` dengan `instance_id` sama; ada `data-m32\backups\dprs-*-before-0002.duckdb` (AC-01) | ⚪ |
| M3.2-W4 | Jalankan lagi `scripts\dev.ps1` (sesi yang sama); `(Get-Item data-m32\keys\audit-hmac-v1.key).Length`; `(Invoke-RestMethod http://127.0.0.1:8000/api/v1/health).components.audit_key` | Panjang `32`; `status ok`, `code` kosong, `active_version 1`; header UI tidak menampilkan masalah kunci (AC-02) | ⚪ |
| M3.2-W5 | `icacls data-m32\keys` dan `icacls data-m32\keys\audit-hmac-v1.key` | Hanya akun Anda sendiri (folder `(OI)(CI)(F)`, file `(F)`); tidak ada `Administrators`, `SYSTEM`, `Users`, atau `Everyone`; health tidak `AUDIT_KEY_PERMISSIONS` (AC-36) | ⚪ |
| M3.2-W6 | Hentikan DPRS. Buat folder `C:\Users\<nama>\Documents\dprs-kunci`; `cd backend; uv run python -m app.cli keys-backup C:\Users\<nama>\Documents\dprs-kunci; $LASTEXITCODE; cd ..`. Lalu jalankan `scripts\dev.ps1`, dan di jendela PowerShell kedua (set `$env:DPRS_DATA_DIR` yang sama) ulangi perintah itu. Terakhir ulangi dengan tujuan `$env:DPRS_DATA_DIR\exports` | Pertama (DPRS berhenti): `Status: TERVERIFIKASI`, `$LASTEXITCODE` = `0`, subfolder `dprs-audit-keys-<waktu>` berisi `audit-hmac-v1.key` dan `manifest.json` dengan `"verification": "verified"`, isi kunci tidak tampil. Kedua (DPRS berjalan): `Status: TIDAK TERVERIFIKASI`, `$LASTEXITCODE` = `4`, manifest `"verification": "unverified"`. Ketiga: ditolak (folder di dalam data DPRS), exit `1`. Tidak ada folder berakhiran `.partial` | ⚪ |
| M3.2-W7 | Hentikan DPRS. Pindahkan `data-m32\keys\audit-hmac-v1.key` ke folder lain; jalankan `scripts\dev.ps1`; lihat header dan health. Hentikan, salin kembali kunci dari backup W6 ke `data-m32\keys\`, jalankan lagi | Saat hilang: Aplikasi "Terbatas" dengan keterangan kunci audit tidak ditemukan, `code AUDIT_KEY_MISSING`, **tidak** ada file kunci baru. Setelah dipulihkan: `audit_key` `ok` | ⚪ |
| M3.2-W8 | Buka `http://127.0.0.1:8000/api/v1/health?q=PENANDA-UJI-123`; lalu `Select-String -Path data-m32\logs\dprs.log -Pattern "PENANDA-UJI-123"` dan `Select-String -Path data-m32\logs\dprs.log -Pattern "app.access"` | Pencarian penanda tanpa hasil; ada baris `app.access: GET /api/v1/health 200` | ⚪ |
| M3.2-W9 | Hentikan DPRS; `Remove-Item Env:DPRS_DATA_DIR`; `cd backend; uv run python -m app.cli info; cd ..` | Folder `data\` asli tidak tersentuh: `schema_version : 1`. Folder `data-m32` dan backup kunci uji boleh dihapus | ⚪ |

### Belum dibuktikan
- ACL Windows di akun **non-Administrator** (CI berjalan sebagai admin): M3.2-W5.
- Perilaku di folder data yang disinkronkan OneDrive atau drive jaringan (izin dapat ditolak → health `AUDIT_KEY_PERMISSIONS`); dicatat untuk M3.7.

## Laporan Milestone 2 — UI Skeleton (2026-12-10)
Rencana Tahap 1: dokumen *DPRS M2 UI Skeleton: Tahap 1 inspeksi dan rencana* (disetujui user 2026-12-10, keputusan K1 basis `main`, K2 folder lokal sebagai alur utama Document Input, K3 `lucide-react`, K4 Vitest + Playwright proporsional).

### Ringkasan implementasi
- **Shell:** sidebar 240 px (≥1024 px), rail ikon 64 px (768–1023 px), drawer (<768 px); header dengan breadcrumb, tiga indikator status (Aplikasi, Database, OCR) dengan detail saat hover/fokus, Instance ID singkat; footer versi UI/backend/API/schema.
- **Status sistem:** satu `SystemStatusProvider` (polling `GET /api/v1/health` 15 detik, berhenti saat tab tersembunyi; `GET /api/v1/system/info` sekali dan setelah backend kembali). Pemetaan status berupa fungsi murni (`features/system/status.ts`): status yang tidak diketahui tidak pernah tampil hijau; timeout dan koneksi gagal dibedakan; error RFC 9457 menampilkan kodenya.
- **Tujuh modul** (`/`, `/input`, `/processing`, `/documents`, `/review`, `/reports`, `/settings`) dari satu konfigurasi `config/navigation.ts`. Semua angka operasional bernilai "—" dengan keterangan "Belum ada data"; tabel menampilkan kolom finalnya dengan empty state dan milestone yang akan mengisinya.
- **Document Input:** alur utama folder lokal (path + "Scan folder" nonaktif sampai M3); pratinjau drag-and-drop sekunder yang hanya membaca nama, ukuran, dan jenis file di memori browser (tidak diunggah, disimpan, atau di-log).
- **Settings:** lima tab hanya-baca (General, Storage, OCR Engine, Processing, System Information) dari data API. Tombol snapshot (fitur M1) dipindah dari halaman utama ke **Settings → Storage**.
- **Backend M1 tidak berubah** (`git diff 6bcd51e -- backend/` kosong). Tidak ada endpoint baru, OCR, ingestion, atau data contoh.

### File
- Baru: `src/app/(app)/` (layout + 7 halaman), `src/app/not-found.tsx`, `src/config/navigation.ts`, `src/components/layout/*`, `src/components/ui/*`, `src/features/{system,dashboard,input,processing,documents,review,settings}/*`, `src/lib/api/{client,system,index}.ts`, `src/lib/format.ts`, `src/lib/page-metadata.ts`, `vitest.config.mts`, `playwright.config.ts`, `e2e/*`.
- Diubah: `src/app/layout.tsx`, `globals.css`, `next.config.ts` (versi UI), `package.json` (0.2.0; `lucide-react` 1.89.0; dev: `vitest` 5.1.2, `@playwright/test` 1.65.2, `@types/node` 22), `scripts/check.sh`, `scripts/check.ps1` (+ unit test frontend, kini 9 langkah), workflow CI (+ job `frontend` di Node 22 dan 24).
- Dihapus: `src/app/page.tsx`, `src/components/backend-status.tsx` (dipecah ke provider, komponen status, dan Settings).

### Hasil testing (Linux, Node 22)
| Pemeriksaan | Hasil |
|---|---|
| ESLint, `tsc --noEmit`, `next build` | Lulus; 8 route statis |
| Vitest (logika murni: status, navigasi, pemeriksaan file) | 13 lulus |
| Playwright (API di-mock; 9 skenario: navigasi + active state 7 modul, status sehat/terbatas/DB error 503/backend mati, empty state tanpa angka, pratinjau file tanpa request, 404 dalam shell, drawer mobile) | 9 lulus |
| Pemeriksaan jaringan saat backend nyata berjalan | Hanya `127.0.0.1`; 0 request eksternal; 0 error console |
| Backend `pytest`, OpenAPI | Lulus (tidak berubah) |

Screenshot: `docs/screenshots/m2-*.png` (1440 px dan mobile 390 px).

### Kriteria penerimaan M2
| # | Kriteria | Status |
|---|---|---|
| 1 | Tujuh modul dapat diakses melalui navigasi | ✅ (Playwright) |
| 2 | Sidebar dan header konsisten di semua halaman | ✅ (satu layout `(app)`) |
| 3 | Active navigation benar | ✅ (Playwright + Vitest) |
| 4 | Status backend dari API aktual | ✅ |
| 5 | Status DuckDB dan Tesseract dari API aktual | ✅ |
| 6 | Loading, error, unavailable, empty state | ✅ |
| 7 | Tidak ada angka operasional fiktif | ✅ |
| 8 | Tidak ada OCR atau ingestion palsu | ✅ |
| 9 | Responsive, nyaman di desktop | ✅ Linux (1440/1024/768/390 px). ✅ Windows PASS (M2-W8, commit `5778bba`) |
| 10 | ESLint, typecheck, production build lulus | ✅ Linux + CI. ✅ Windows PASS (`scripts/check.ps1`, M2-W2, commit `5778bba`) |
| 11 | Tidak ada perubahan tidak disengaja pada backend M1 | ✅ |
| 12 | Repository DESKON tidak disentuh | ✅ |

### Uji Windows M2 (dijalankan user)
Diuji user di laptop Windows pada 2026-12-10, commit `5778bba` (`5778bbaad1d1304040ae879f7cb00ec00e05e4dc`). Seluruh W1–W8 dilaporkan PASS. Kolom *Langkah* dan *PASS bila* adalah prosedur; perintah PowerShell rinci dan kriteria lengkap ada di panduan acceptance M2 yang dipakai saat pengujian.

| # | Langkah | PASS bila | Hasil (`5778bba`) |
|---|---|---|---|
| M2-W1 | `git pull`; `cd frontend; npm install; cd ..` | Tanpa error, tanpa UAC | ✅ PASS |
| M2-W2 | `powershell -ExecutionPolicy Bypass -File scripts\check.ps1` | Ringkasan berisi **9** baris PASS (termasuk `frontend: unit tests`), `ALL CHECKS PASSED` | ✅ PASS |
| M2-W3 | `scripts\dev.ps1`, buka http://127.0.0.1:3000, klik ketujuh menu | Setiap halaman terbuka; menu aktif tersorot; breadcrumb dan judul sesuai | ✅ PASS |
| M2-W4 | Lihat header dan Dashboard → Status sistem | Aplikasi, Database, OCR "Normal" (atau "Terbatas" bila bahasa OCR kurang); Instance ID sama dengan M1 | ✅ PASS |
| M2-W5 | Hentikan backend saja: `scripts\stop.ps1 -Ports 8000`, tunggu ≤ 15 detik | Header: Aplikasi "Tidak terhubung", Database dan OCR "Tidak diketahui"; tidak ada yang hijau | ✅ PASS |
| M2-W6 | Settings → kelima tab; Storage → **Buat snapshot** (backend hidup) | Data sesuai `app.cli info`; snapshot muncul di `data\snapshots\` | ✅ PASS |
| M2-W7 | Document Input → pilih beberapa file PDF dan non-PDF | Daftar menampilkan ukuran dan hasil pemeriksaan; tombol "Scan folder" dan "Masukkan ke DPRS" nonaktif; tidak ada file yang tersalin ke `data\` | ✅ PASS |
| M2-W8 | Perkecil jendela browser (≈ 1000 px, ≈ 760 px, ≈ 400 px) | Sidebar menjadi rail ikon, lalu tombol menu + drawer; konten tetap terbaca | ✅ PASS |

## Laporan Milestone 1 — Project Foundation (revisi DuckDB, 2026-12-09)

### Ringkasan implementasi
- **Backend** (`backend/`): FastAPI app factory dengan lifespan: layout data dir, bersihkan `temp/`, logging, buka DuckDB, migrasi otomatis (dengan backup), start `DatabaseWriter`. Saat berhenti: writer menghabiskan antrean, `CHECKPOINT`, file DB dilepas.
- **Database DuckDB 2.0.1** (menggantikan SQLite/SQLAlchemy/Alembic): `db/connection.py` (pengaturan, pesan jelas bila file terkunci/versi tidak cocok), `db/migrations.py` (migrasi SQL + checksum + backup otomatis), `db/writer.py` (penulis tunggal, commit berkelompok, task gagal tidak membatalkan task lain), `db/snapshot.py` (snapshot DuckDB/Parquet konsisten), `repositories/app_meta.py`, `migrations/0001_initial.sql`.
- **Konfigurasi:** `pydantic-settings` (prefix `DPRS_`), `DPRS_DB_MEMORY_LIMIT`, `DPRS_DB_THREADS` tervalidasi; host wajib loopback.
- **API:** `GET /api/v1/health` (database: versi DuckDB, versi skema, memory_limit, threads, writer; Tesseract), `GET /api/v1/system/info` (`instance_id` stabil), `POST /api/v1/system/snapshots`. Error RFC 9457. OpenAPI di `docs/openapi.json`.
- **CLI** (backend mati): `python -m app.cli info | snapshot | backup`. `python -m app` menolak start dengan pesan jelas bila DB sedang dipakai.
- **Standar integrasi:** UUIDv7, storage resolver (termasuk `backups/`, `snapshots/`).
- **Frontend:** status backend (info DuckDB) + tombol **Buat snapshot**; "Backend tidak terhubung" bila backend mati.
- **Skrip:** `dev.sh`, `check.sh`, `dev.ps1`, `stop.ps1` (hanya proses DPRS), `check.ps1` (W5, ringkasan PASS/FAIL), `lock-tests.ps1` (W5b).

### Hasil testing (Linux, Python 3.13.18, Node 22, Tesseract 5.3.4, DuckDB 2.0.1)
| Pemeriksaan | Hasil |
|---|---|
| pytest | **64 lulus**, dijalankan 3× berturut-turut tanpa flakiness |
| ruff, mypy `--strict` (app + tests) | lulus |
| OpenAPI sinkron, eslint, `tsc`, `next build` | lulus |
| Uji manual | health `ok`; instance kedua ditolak dengan pesan jelas; snapshot dari UI; `kill -9` backend lalu start ulang → data dan `instance_id` utuh; CLI `info` setelah backend berhenti |

Cakupan test database: pengaturan memory/threads/ekstensi; migrasi baru, idempoten, backup sebelum migrasi, rollback migrasi gagal, checksum, DB lebih baru dari kode, celah nomor migrasi; lock lintas proses (terbuka → ditolak, ditutup → bisa dibuka); 8 thread × 100 tulis pada baris yang sama tanpa konflik melalui writer; task gagal dalam kelompok; stop menghabiskan antrean; crash keras (`os._exit`) dengan transaksi belum di-commit; snapshot DuckDB dan Parquet saat aplikasi berjalan; CLI saat aplikasi berjalan dan mati.

**Hasil di Linux bukan bukti penerimaan di Windows.** Skrip `.ps1` dan perilaku DuckDB di Windows belum dijalankan oleh saya; lihat W1–W14.

### Kriteria penerimaan
| # | Kriteria | Status |
|---|---|---|
| 1 | Clone → README → jalan tanpa ubah kode | ✅ Linux dan Windows (W1–W14) |
| 2 | `/api/v1/health` 200 dengan status, versi, database, Tesseract | ✅ |
| 3 | Tanpa Tesseract → `degraded`, app tetap jalan | ✅ (test) |
| 4 | UI status; backend mati → "Backend tidak terhubung" | ✅ |
| 5 | Database di `DPRS_DATA_DIR`; migrasi idempoten | ✅ DuckDB (test) |
| 6 | Tanpa path absolut di kode; konfigurasi via `.env` | ✅ |
| 7 | Backend hanya listen di `127.0.0.1` | ✅ |
| 8 | pytest, lint, typecheck lulus | ✅ |
| 9 | `data/`, `.env`, `.venv`, `node_modules` tidak ter-commit | ✅ |
| 10 | PROJECT_STATUS diperbarui | ✅ |
| 11 | `instance_id` tetap setelah restart | ✅ (test + kill -9) |
| 12 | Error `application/problem+json` | ✅ |
| 13 | UUIDv7 & penolakan path traversal | ✅ |
| 14 | `docs/openapi.json` sinkron | ✅ |
| 15 | Tidak ada referensi ke DESKON di kode | ✅ |
| 16 | DuckDB dipatok tepat; memory/threads via env | ✅ |
| 17 | Satu jalur penulisan DB, worker tetap bisa paralel | ✅ writer + test 8 thread |
| 18 | Snapshot konsisten saat berjalan; akses langsung setelah berhenti | ✅ (test) |
| 19 | Backup otomatis sebelum migrasi + prosedur pemulihan terdokumentasi | ✅ (test + DATABASE.md) |

### Windows acceptance test (dijalankan user di laptop Windows)
Jalankan di PowerShell biasa (**bukan** "Run as administrator"), dari folder repo DPRS (folder yang berisi `backend`, `frontend`, `scripts`). Catat hasil tiap langkah.

Skrip yang dipakai hanya menyentuh proses DPRS: `dev.ps1` menghentikan proses yang ia jalankan sendiri, `stop.ps1` hanya menghentikan proses yang command line atau executable-nya berada di folder DPRS ini. Tidak ada skrip yang mematikan proses berdasarkan nama (`python`, `node`) atau sekadar berdasarkan port. Ketiga skrip (`check.ps1`, `lock-tests.ps1`, `stop.ps1`) juga dijalankan oleh CI di Windows PowerShell 5.1 pada `windows-latest`.

**Hasil di laptop Windows user** (dilaporkan user 2026-12-10, commit `f0036a8`; Windows 64-bit, Python 3.13.18, DuckDB 2.0.1, Node.js 24)
| Langkah | Hasil |
|---|---|
| W1–W4 (instalasi tanpa Administrator) | ✅ Prasyarat terbukti oleh W5 (uv, Node, dependensi backend/frontend terpasang); tidak dilaporkan terpisah |
| W5 `check.ps1` | ✅ PASS: 8/8 langkah, pytest 74 passed, lint/typecheck/build PASS, OpenAPI PASS |
| W5b `lock-tests.ps1` | ✅ PASS: 5/5 putaran, 4/4 test lock di setiap putaran |
| W6–W11 (start, UI, snapshot, lock saat berjalan, buka snapshot, stop, akses DB setelah berhenti, backup) | ✅ PASS |
| W12 (crash + recovery) | ✅ PASS setelah perbaikan `stop.ps1` (`9b4d1b0`); percobaan pertama gagal, lihat *Temuan W12* |
| W13 (memory/threads via `.env`) | ✅ PASS |
| W14 (isolasi: Tesseract, PATH, `markitdown-project` tidak berubah) | ✅ PASS |
| Pemeriksaan akhir | ✅ `check.ps1` ALL CHECKS PASSED; `lock-tests.ps1` 5/5 PASS; `app.cli info`: DuckDB 2.0.1, schema 1, Instance ID tetap; working tree bersih di `f0036a8` |

**A. Instalasi tanpa Administrator**
| # | Langkah | Hasil yang diharapkan |
|---|---|---|
| W1 | `uv --version`; `node --version`; `& "<path tesseract.exe>" --list-langs` | uv ada, Node ≥ 22, daftar bahasa memuat `eng` dan `ind`. Tidak ada prompt UAC |
| W2 | `git clone …`; `git checkout milestone-1-foundation`; `Copy-Item .env.example .env`; isi `DPRS_TESSERACT_CMD` dengan path Tesseract yang ada | `.env` berisi path dengan `/` |
| W3 | `cd backend; uv sync` | Python 3.13 dipakai/diunduh per-user; `duckdb==2.0.1` terpasang. Cek: `uv run python -c "import duckdb,sys; print(duckdb.__version__, sys.version)"` → `2.0.1 3.13.x` |
| W4 | `cd ..\frontend; npm install` | Selesai tanpa error dan tanpa UAC |
| W5 | Dari folder repo: `powershell -ExecutionPolicy Bypass -File scripts\check.ps1` | **PASS**: tabel *Ringkasan W5* berisi 8 baris `PASS` (ruff check, ruff format, mypy, pytest, openapi, lint, typecheck, build), lalu `ALL CHECKS PASSED`, exit 0. Di blok *short test summary info*, `SKIPPED` hanya boleh untuk test symlink (bila Windows tidak mengizinkan symlink tanpa Developer Mode). **FAIL**: ada baris `FAIL`, ada `FAILED`/`ERROR`, atau test lock/`test_windows_api_detects_holder…` berstatus `SKIPPED` |
| W5b | Dari folder repo: `powershell -ExecutionPolicy Bypass -File scripts\lock-tests.ps1` | Skrip menjalankan **tepat** 3 test lock (4 item, karena test pertama punya varian `ro` dan `rw`) sebanyak 5 putaran, dan menghitung item yang benar-benar dieksekusi dari laporan JUnit pytest. **PASS**: setiap putaran 4 baris `PASS`, diakhiri `W5b PASS: 5/5 putaran`, exit 0. **FAIL**: ada `FAIL` (gagal, skipped, atau jumlah item ≠ 4); skrip otomatis mencetak output pytest putaran itu dan hasil `diagnose_lock.py` (database sementara, bukan data DPRS) |

**B. Operasi database**
| # | Langkah | Hasil yang diharapkan |
|---|---|---|
| W6 | `scripts\dev.ps1`, buka http://127.0.0.1:3000 | Database: Normal, `DuckDB 2.0.1 · skema v1 · RAM maks ~954 MiB · 2 thread`; Tesseract: Normal. Catat **Instance ID** |
| W7 | Klik **Buat snapshot** | Muncul `data/snapshots/<id>/`; folder berisi `dprs-snapshot.duckdb` dan `manifest.json` |
| W8 | Saat DPRS masih jalan, di PowerShell lain: `cd backend; uv run python -m app.cli info` | Gagal dengan pesan "Database sedang dipakai proses lain" (kode keluar 2) |
| W9 | Saat DPRS masih jalan, buka snapshot: `uv run python -c "import duckdb; print(duckdb.connect(r'..\data\snapshots\<id>\dprs-snapshot.duckdb', read_only=True).sql('select * from app_meta'))"` | Menampilkan `instance_id` yang sama dengan W6 |

**C. Restart, recovery, akses setelah berhenti**
| # | Langkah | Hasil yang diharapkan |
|---|---|---|
| W10 | Ctrl+C di jendela dev; lalu `powershell -ExecutionPolicy Bypass -File scripts\stop.ps1` | Kedua proses berhenti; `stop.ps1` mencetak `Port 8000: bebas` dan `Port 3000: bebas`. `stop.ps1` hanya menghentikan proses yang berasal dari folder DPRS ini; program lain di port tersebut dilaporkan `BUKAN proses DPRS, tidak dihentikan` (exit 3) |
| W11 | Setelah berhenti: `cd backend; uv run python -m app.cli info`, lalu `uv run python -m app.cli backup` | `info` menampilkan duckdb 2.0.1, skema 1, instance_id sama; backup muncul di `data\backups\` |
| W12 | Simulasi crash: jalankan `dev.ps1`, lalu di PowerShell lain `powershell -ExecutionPolicy Bypass -File scripts\stop.ps1 -Ports 8000` (output memuat `milik DPRS [<pid>(python.exe) <- <pid>(python.exe)]`) (mematikan paksa **hanya** backend DPRS; jendela dev ikut berhenti karena backend hilang); jalankan `dev.ps1` lagi | DPRS start normal, Database Normal, **Instance ID sama** dengan W6 |
| W13 | Konfigurasi resource: set `DPRS_DB_MEMORY_LIMIT=512MB` dan `DPRS_DB_THREADS=1` di `.env`, jalankan ulang | UI menampilkan RAM maks ~488 MiB dan 1 thread |
| W14 | Isolasi: periksa bahwa `D:\MSSQL\markitdown-project` dan instalasi Tesseract tidak berubah, dan PATH tidak berubah (`$env:Path` sebelum/sesudah) | Tidak ada perubahan |

**Pemeriksaan akhir M1** (setelah W1–W14): jalankan berurutan, lalu kirim output-nya.
```powershell
git rev-parse --short HEAD                      # commit yang diuji
powershell -ExecutionPolicy Bypass -File scripts\check.ps1        # W5 ulang
powershell -ExecutionPolicy Bypass -File scripts\lock-tests.ps1   # W5b ulang
cd backend; uv run python -m app.cli info; cd ..                 # DPRS harus dalam keadaan berhenti
```
PASS bila: W1–W14 sesuai kolom hasil, `ALL CHECKS PASSED`, `W5b PASS: 5/5 putaran`, `app.cli info` menampilkan `duckdb_version : 2.0.1`, `schema_version : 1`, dan Instance ID yang sama dengan W6.

Bila satu langkah gagal, kirim seluruh output langkah itu dan output `uv run python -m app.cli info` (jika relevan).

### Perbaikan setelah W5 di Windows user (2026-12-10)
W5 user: 58 lulus, 3 gagal (`test_other_process_cannot_open_while_open_and_can_after_close`, `test_second_open_in_same_process_reports_lock_from_other_process`, `test_cli_when_stopped_and_when_running`).

**Akar masalah** (direproduksi di runner GitHub Actions `windows-latest`, `scripts/diagnose_lock.py`): DuckDB di Windows tidak memakai kata "lock". Pesannya `IO Error: Cannot open file "…": The process cannot access the file because it is being used by another process.` + `File is already open in <exe> (PID n)`. Bagian pertama berasal dari OS dan **mengikuti bahasa Windows**. Klasifikasi lama (`"lock" in message`) selalu gagal di Windows, sehingga error jatuh ke `DatabaseOpenError`. Di test pertama, exception itu tidak tertangkap oleh probe, sehingga stdout kosong. Proteksi single-instance sendiri **tetap bekerja** (proses kedua memang ditolak); yang salah hanya klasifikasi dan pesannya.

**Perbaikan** (`backend/app/db/connection.py`):
1. Mengenali penanda yang ditulis DuckDB sendiri (berbahasa Inggris, tidak dilokalkan): `Could not set lock on file` / `Conflicting lock is held` (Linux/macOS), `File is already open in` (Windows).
2. Di Windows, fallback yang tidak bergantung bahasa: `CreateFileW` pada file yang sama, lalu memeriksa error 32 (sharing violation) / 33 (lock violation). Diagnosis menunjukkan DuckDB membuka file dengan share mode 0, sehingga semua mode akses gagal dengan error 32 selama file dipegang.
3. Pesan lock menyebut proses pemegang, mis. `Dipegang oleh: C:\…\python.exe (PID 8952)`. Sejak M3.2 (review PR #5) hanya nama program dan PID yang ditampilkan: `Dipegang oleh: python.exe (PID 8952)`.
4. Error lain yang kebetulan memuat "lock" (mis. "block") tidak lagi salah diklasifikasi.

**Test** (tidak ada yang dihapus atau dijadikan skip): probe kini mencetak tipe dan pesan exception asli. Probe read-only **dan** read-write sama-sama ditolak saat backend berjalan dan berhasil setelah berhenti. Ditambahkan test PID pemegang, 5 siklus buka/tutup, file rusak ≠ lock, pesan Windows berbahasa Indonesia tanpa suffix DuckDB, serta cek Windows API (hanya berjalan di Windows; di Linux tercatat skipped). CI `backend-tests` menjalankan seluruh test di Windows dan Linux, lalu menjalankan test lock 10 kali.

**Hasil:** Linux 76 lulus, 1 skipped (test khusus Windows). `windows-latest` (Windows Server, UI bahasa Inggris, Python 3.13.17, DuckDB 2.0.1): semua test lulus dan test lock lulus 10 kali berturut-turut (commit `561abca`). **Validasi akhir tetap W5 di laptop user**, karena runner CI bukan laptop user dan bahasa Windows-nya berbeda.

### Temuan W12 di Windows user (2026-12-10)
**Gejala:** `stop.ps1 -Ports 8000` melaporkan backend DPRS sebagai "BUKAN proses DPRS". Proses yang listen di port 8000 (PID 20580) adalah `python.exe -m app` dari `%APPDATA%\uv\python\cpython-3.13-…\python.exe`; parent-nya (PID 14036) adalah `D:\MSSQL\DPRS\backend\.venv\Scripts\python.exe -m app`.

**Akar masalah:** di Windows, `.venv\Scripts\python.exe` adalah *launcher*. Launcher ini menjalankan interpreter dasar sebagai **proses anak**, dan anak itulah yang membuka port. Bila venv dibuat dari Python yang dikelola uv, executable dan command line proses anak tidak memuat path repo. `stop.ps1` lama hanya memeriksa proses pemilik port. Bug ini direproduksi di CI (`windows-uv-managed-python`): `stop.ps1` versi `5d478c9` gagal pada kasus 4 dan 5 dengan exit 3. Di CI sebelumnya bug tidak muncul karena venv dibuat dari Python `setup-python`, bukan Python terkelola uv.

**Perbaikan** (`scripts/stop.ps1`): proses pemilik port dianggap milik DPRS bila proses itu **atau leluhurnya** berjalan dari folder DPRS ini. Setiap langkah ke atas divalidasi:
- hanya `python`, `pythonw`, `uv`, `node` yang ditelusuri, maksimal 6 tingkat; PowerShell, cmd, dan explorer tidak pernah ditelusuri;
- parent harus dibuat **sebelum** child, sehingga PID parent yang sudah dipakai ulang oleh proses lain ditolak;
- proses DPRS teratas dihentikan beserta turunannya (`taskkill /T /F`).

Proses asing tetap dibiarkan (exit 3). Ditambahkan opsi `-WhatIf` untuk melihat apa yang akan dihentikan tanpa menghentikannya.

**Regression test** `scripts/tests/stop.tests.ps1` (6 kasus):
1. Python asing;
2. Python asing yang dijalankan Python asing;
3. Python asing dengan working directory di DPRS;
4. parent venv DPRS dengan child interpreter di luar repo;
5. backend asli `uv run python -m app`;
6. frontend `next dev`.

CI menjalankan test ini di `windows-latest` dengan Python biasa (6/6 PASS) dan dengan Python terkelola uv seperti di laptop user (kasus 1–5 PASS; versi lama gagal di kasus 4 dan 5). **W12 belum PASS sampai diuji ulang di laptop user.**

### Penyimpangan dari rencana
- Database diganti dari SQLite ke DuckDB atas keputusan user (ADR-04 direvisi).
- Health tidak menampilkan path data dir (ADR-25).
- Belum ada unit test frontend (lint, typecheck, build, dan uji browser saja). Diusulkan mulai M2.

### Pekerjaan berikutnya
- Finalisasi PR #3 dan keputusan merge, lalu persiapan Milestone 3 — Claim Submission & Document Input (setelah disetujui user). *Selesai: PR #3 di-merge (`bdff04e`); Tahap 1 M3 berjalan.*

## Log pekerjaan
| Tanggal | Pekerjaan | File | Test |
|---|---|---|---|
| 2026-12-11 | Revisi review PR #5: FK komposit `source_scans` → `sources`; rantai riwayat tanpa FK self-reference (spike 4: snapshot gagal) dengan penegakan repository dan `broken_references()`; `keys-backup` berstatus `verified`/`incomplete`/`unverified` (exit 0/3/4) dengan folder `.partial`; pesan error database dan lock tanpa path | `backend/migrations/0002_…sql`, `app/services/key_backup.py`, `app/db/connection.py`, `app/__main__.py`, `app/repositories/{locations,assignments}.py`, DATABASE v0.6.1, ARCHITECTURE v0.8.1 | spike 4–5, 36 kasus constraint, snapshot dengan semua tabel M3, 4 kondisi `keys-backup` (termasuk backend uvicorn berjalan), error tanpa path |
| 2026-12-11 | M3.2 fondasi skema dan audit (PR #5): migrasi 0002 (19 tabel), spike DuckDB, aturan tulis + `@writer_only` + test statis, repository rantai lokasi/penugasan, error M3, kunci audit + health + `keys-backup`, log akses templat dan redaksi exception; `tzdata` untuk Windows (temuan CI) | `backend/`, `frontend/src` (tipe health), docs | Backend 210 lulus + 3 khusus Windows (Linux); frontend Vitest 15, Playwright 9; CI lihat PR #5 |
| 2026-12-11 | Keputusan Tahap 1 M3 (OQ-01…OQ-23) dan ADR-50 dicatat; dokumen acuan direvisi: penugasan segmen per pengajuan, riwayat lokasi per path, `processing_runs` dan `source_scans`, status dan pembatalan scan, siklus status pengajuan, `PdfInspector` dengan soft/hard timeout, verifikasi integritas PDF; spesifikasi M3 masuk repo. Tanpa perubahan kode atau migrasi | ARCHITECTURE, DATABASE, API, DOCUMENT_STANDARD, INTEGRATION, PROJECT_STATUS, M3_SPECIFICATION (PR dokumentasi) | – (dokumentasi); revisi setelah review PR #4: penegakan invarian rantai penugasan dan lokasi, kapasitas `PdfInspector`, verifikasi integritas tanpa cache, perlindungan pengajuan ganda, keputusan E-24 |
| 2026-12-10 | PR #2 (M2 UI Skeleton) di-merge ke `main` (`7d87eba`) oleh user setelah final review (READY TO MERGE, tanpa temuan Critical/High/Medium); branch dokumentasi PR #3 diperbarui dari `main` | PROJECT_STATUS (PR #3) | CI 6/6 pada `cb1259d` |
| 2026-12-10 | Koreksi dokumentasi setelah review user atas PR #3: nama file pindah ke lokasi; pengajuan `closed`; kunci HMAC (pembuatan, akses, backup/restore, rotasi, kehilangan; HMAC bukan enkripsi); episode tanpa SEP tidak dideduplikasi otomatis, penggabungan lewat keputusan; istilah pengajuan vs berkas klaim; keputusan merujuk `run_id` dan temuan; riwayat penugasan vs keputusan; matriks privasi per kanal; batas fondasi M3; ketersediaan data per milestone di INTEGRATION. ADR-40…49 dan invarian tidak berubah | ARCHITECTURE, DATABASE, DOCUMENT_STANDARD, API, INTEGRATION, PROJECT_STATUS, references/ (PR #3) | – (dokumentasi) |
| 2026-12-10 | Keputusan arsitektur pemeriksaan klaim disetujui (Q-27, Q-31, F-01…F-05) dan dicatat sebagai ADR-40…49 + tujuh invarian; rancangan entitas; standar dokumen direvisi; roadmap sementara M3–M12; referensi OCR + referensi domain dibawa ke `main` | ARCHITECTURE, DATABASE, DOCUMENT_STANDARD, API, INTEGRATION, ENVIRONMENT, PROJECT_STATUS, references/ (PR dokumentasi) | – (dokumentasi) |
| 2026-12-10 | Windows acceptance M2 W1–W8 PASS di laptop user, commit yang diuji `5778bba`; CI 6/6 PASS. PR #2 masih Draft dan belum di-merge | PROJECT_STATUS | Hasil user; CI 6/6 |
| 2026-12-10 | M2 UI Skeleton: shell, 7 modul, status API, Vitest + Playwright, CI frontend Node 22/24 | `frontend/`, scripts, workflow, docs | Vitest 13, Playwright 9, lint/typecheck/build |
| 2026-12-10 | PR #1 di-merge ke `main` (`6bcd51e`) | – | CI hijau |
| 2026-12-10 | Windows acceptance M1 W1–W14 PASS di laptop user (`f0036a8`); M1 diterima; rencana M2 Tahap 1 disetujui (K1 basis `main`, K2 folder lokal, K3 `lucide-react`, K4 Vitest + Playwright proporsional) | PROJECT_STATUS | Hasil user |
| 2026-12-10 | Temuan W12: `stop.ps1` menelusuri leluhur proses tervalidasi (venv launcher + Python terkelola uv); regression test `scripts/tests/stop.tests.ps1`; job CI `windows-uv-managed-python` | `scripts/stop.ps1`, `scripts/tests/stop.tests.ps1`, workflow, PROJECT_STATUS | CI: 6/6 dan 5/5 PASS; versi lama terbukti gagal |
| 2026-12-10 | Persiapan acceptance Windows: `stop.ps1` hanya menghentikan proses DPRS; `check.ps1` dengan ringkasan PASS/FAIL; `lock-tests.ps1` (W5b); CI menjalankan ketiganya di Windows PowerShell 5.1 | `scripts/*.ps1`, workflow, PROJECT_STATUS, README | CI windows-latest |
| 2026-12-10 | Perbaikan deteksi lock DuckDB di Windows (temuan W5); CI Windows + Linux | `app/db/connection.py`, tests, `.github/workflows/backend-tests.yml`, `scripts/diagnose_lock.py` | 76 lulus (Linux), semua lulus (windows-latest) |
| 2026-12-10 | Referensi OCR diganti ke `convert.py` v4; ADR-11 diperbarui | `docs/references/OCR_REFERENCE_CONVERT_PY.md` (branch `docs/ocr-reference`), ARCHITECTURE, ENVIRONMENT | – |
| 2026-12-09 | SQLite diganti DuckDB 2.0.1: migrasi SQL, writer tunggal, snapshot, backup, CLI | backend/app/db, migrations, tests, docs | 64 test lulus |
| 2026-12-09 | Persyaratan lingkungan: tanpa Admin, Tesseract yang ada via `.env`, engine OCR via benchmark M4 (*penomoran lama*; kini M5 Extraction Engine) | `ENVIRONMENT.md`, README, ARCHITECTURE | – |
| 2026-12-09 | Milestone 1 diimplementasikan dan diuji | backend/, frontend/, scripts/, docs/ | 40 test + lint/type/build lulus |
| 2026-12-09 | Rancangan + A-11 disetujui; referensi DESKON dicatat; M1 dimulai | docs | – |
| 2026-12-09 | Repo ditetapkan: github.com/glodyk/DPRS (masih kosong). Rancangan integration-ready DESKON: API v1, UUIDv7, standar metadata/Markdown, storage per document_id | `ARCHITECTURE.md`, `API.md`, `DOCUMENT_STANDARD.md`, `INTEGRATION.md`, `DATABASE.md`, `ANALISIS_AWAL.md` | – |
| 2026-12-09 | Keputusan: cek kelengkapan + rekap matching masuk ruang lingkup, setelah M5 (*penomoran lama*; kini M4, M8, M10) | `PROJECT_STATUS.md`, `DATABASE.md` | – |
| 2026-12-09 | Analisis video demo (frame), evaluasi arsitektur, rancangan M1, risiko | `ANALISIS_AWAL.md`, `docs/*` | – |

## Berikutnya
Review PR #5 (M3.2) setelah CI 6/6, lalu Windows acceptance M3.2-W1…W9. Setelah M3.2 diterima dan di-merge: slice M3.3 (profil, faskes, pengajuan). Contoh sintetis untuk OQ-19 dibutuhkan sebelum slice M3.5.
