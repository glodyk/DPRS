# DPRS M3 — Spesifikasi Teknis Claim Submission & Document Input

Status: **v0.2.2** (2026-12-11: v0.2 direvisi setelah review PR #4; v0.2.1 mencatat nama yang difinalkan saat M3.2; v0.2.2 FK setelah review PR #5). v0.1 (2026-12-10) direview user; keputusan open questions OQ-01…OQ-23, E-24, dan ADR-50 diterapkan di versi ini. Dokumen ini adalah acuan implementasi M3.2–M3.7 bersama ARCHITECTURE, DATABASE, API, dan DOCUMENT_STANDARD; bila berbeda, dokumen acuan tersebut yang berlaku dan perbedaannya dilaporkan.

## 1. Executive Summary

M3 dibangun di atas fondasi M1 tanpa mengubah tabel M1. Semua keputusan kritis dari review v0.1 sudah diambil user pada 2026-12-11 (bagian 14), termasuk ADR-50: penugasan segmen berlaku **per pengajuan**. Satu hal masih menunggu: contoh sintetis format nomor SEP dan nama folder (OQ-19), yang baru dibutuhkan pada slice M3.5.

Ringkasan isi M3:

- **Masukan:** faskes, pengajuan klaim (satu jenis RI/RJ, dibuat `open`), relasi susulan/koreksi/kirim ulang, folder sumber (path diketik).
- **Registrasi:** scan rekursif oleh worker lokal dengan status dan pembatalan, SHA-256, satu `document_id` per konten, satu `document_location` per konten per path (riwayat per path lewat `replaces_location_id`), jumlah halaman lewat `PdfInspector` (`pypdf`), kerangka halaman, satu segmen dugaan per file.
- **Dugaan:** episode dan berkas klaim dugaan dari nama file, penugasan usulan `proposed` (`origin=file_name`) atau `unassigned` per segmen per pengajuan. Tidak ada deduplikasi episode otomatis kecuali SEP `confirmed`; kemiripan hanya menjadi saran gabung.
- **Keputusan:** profil petugas (terpilih server-side), keputusan `confirm`/`assign` atas penugasan segmen, `merge` episode dan pembatalannya, penutupan pengajuan, semuanya append-only dan diaudit dengan kunci HMAC per instalasi.
- **Di luar M3:** OCR, teks halaman, klasifikasi, ekstraksi field, kelengkapan, rekonsiliasi, keputusan pembayaran.

Rancangan dipecah menjadi enam slice (M3.2 sampai M3.7) yang masing-masing dapat di-merge dan diuji terpisah. Urutan teraman: skema dan fondasi audit lebih dulu, scan kemudian, keputusan petugas terakhir. Perkiraan total: 2 slice besar (scan, keputusan), 3 sedang, 1 kecil.

Pembedaan tujuh istilah yang dipakai di seluruh dokumen ini:

| Istilah | Tabel | Satu baris berarti | Kunci alami | Contoh |
| --- | --- | --- | --- | --- |
| Pengajuan klaim (`submission`) | `claim_submissions` | Satu kiriman faskes untuk satu periode dan satu jenis klaim | tidak ada (UUIDv7) | RS A, 2026-11, RJ, `initial` |
| Berkas klaim (`claim`) | `claims` | Satu episode di dalam satu pengajuan | (`submission_id`, `episode_id`) | Berkas SEP X pada pengajuan RJ November |
| Episode pelayanan (`episode`) | `episodes` | Satu pelayanan ber-SEP, lintas pengajuan | `sep_number` hanya bila `confirmed` | SEP X, status `hint` |
| Dokumen PDF (`document`) | `documents` | Satu konten PDF unik | `sha256` | Konten 9f2c…, 6 halaman |
| Lokasi dokumen (`document_location`) | `document_locations` | Satu konten yang ditemukan pada satu path, dengan nama filenya | (`source_id`, `relative_path`) + rantai `replaces_location_id`; satu lokasi terkini per path | `RJ/0001…123.pdf` di sumber S1 |
| Segmen dokumen (`document_segment`) | `document_segments` | Rentang halaman dalam satu dokumen | tidak ada | Halaman 1–6, `m3_whole_file` |
| Penugasan segmen (`segment_assignment`) | `segment_assignments` | Satu keadaan keterkaitan segmen ke berkas **di satu pengajuan**, tidak pernah diubah | aktif = baris per (`segment_id`, `submission_id`) yang tidak digantikan (ADR-50) | Segmen → berkas SEP X di pengajuan P, `proposed` |

Catatan penting: dokumen dan lokasi tidak terikat pada pengajuan secara langsung. Pengajuan memiliki sumber, sumber memiliki lokasi, dan lokasi menunjuk dokumen. Segmen melekat pada dokumen, sehingga satu dokumen yang muncul di dua pengajuan memiliki **segmen yang sama** tetapi **rantai penugasan terpisah per pengajuan**, masing-masing ke berkas di pengajuan itu (ADR-50, keputusan OQ-07).

## 2. Audit kondisi repository

Audit dilakukan pada `main` @ `bdff04e` (setelah PR #2 dan PR #3 di-merge), membaca kode dan dokumen langsung.

### 2.1 Backend

| Area | Kondisi aktual | Relevansi M3 |
| --- | --- | --- |
| Struktur | `app/{api/v1, core, db, repositories, schemas, services, processors}`, sekitar 1.545 baris kode aplikasi | Pola lapisan sudah ada, isi baru minimal |
| Router | `api/v1/__init__.py` menggabungkan `health` dan `system`; endpoint `def` sinkron | Router M3 ditambahkan dengan pola yang sama |
| Dependensi API | `api/deps.py`: `SettingsDep`, `DatabaseDep`, `WriterDep`, `StorageDep` dari `app.state` | Dipakai ulang; tambah dependensi profil aktif dan kunci audit |
| Repository | Hanya `repositories/app_meta.py`: fungsi SQL biasa yang menerima `con` | Pola untuk repository M3; append-only ditegakkan di sini |
| Service | `services/system.py` (cek database, deteksi Tesseract) | Belum ada service domain |
| Schema | `schemas/system.py` (Pydantic v2) | Pola untuk schema M3 |
| Processor | `processors/{pdf,ocr,markdown}/__init__.py` kosong | `processors/pdf` tempat pembaca jumlah halaman |
| ID | `core/ids.py`: `new_id()` UUIDv7, `is_uuid7()` | Dipakai semua ID M3 |
| Error | `core/errors.py`: `DPRSError(status, code, title, detail, **extra)`, `NotFoundError`, `PathOutsideRootError`, `InvalidIdError`; 422 `VALIDATION_ERROR` dengan `errors[{loc,msg,type}]`; 500 `INTERNAL_ERROR` | Tambah kelas error domain M3 |
| Storage | `core/storage.py`: `resolve_within()` menolak path absolut, drive Windows, dan `..`; `atomic_write_*`; layout `data_dir` | Belum ada `keys/`; perlu ditambah |
| Config | Prefix `DPRS_`, `.env` di root repo; `host` dibatasi loopback | Tambah konfigurasi scan dan `PdfInspector`: `DPRS_PDF_INSPECT_TIMEOUT_S` (awal 30), `DPRS_PDF_INSPECT_MAX_STUCK` (awal 2), `DPRS_PDF_INSPECT_MODE` (`thread`/`process`) |
| Logging | Konsol + `logs/dprs.log` berotasi; `uvicorn.access` level WARNING | Log akses praktis tidak tercatat (lihat 2.5) |

### 2.2 Database dan penulisan

- Tabel yang ada: `schema_migrations`, `app_meta` (`instance_id`), `settings` (belum dipakai). Tidak ada tabel domain.
- Migrasi `migrations/NNNN_nama.sql`, wajib berurutan, checksum diverifikasi, DB yang lebih baru dari kode ditolak, backup otomatis `backups/dprs-<waktu>-before-NNNN.duckdb`, satu transaksi per file + hook Python, lalu `CHECKPOINT`.
- `DatabaseWriter`: satu thread; `write(fn, transactional=True, timeout=60)`. Tugas yang datang berdekatan dikomit sebagai satu grup (maksimal 200 tugas, jendela 50 ms); bila grup gagal, setiap tugas diulang sendiri setelah `ROLLBACK`.
- Konsekuensi untuk M3: fungsi tugas writer harus **murni database** (tanpa efek samping file, karena dapat dijalankan dua kali), get-or-create harus berjalan di dalam fungsi writer, dan pemanggil memblok sampai commit (batas 60 detik).
- Pembacaan: `Database.reader()` membuat cursor per request.

### 2.3 Frontend

- Next.js 16.5.1, React 19.3.1, Tailwind 4.3.3. Halaman `src/app/(app)/`: Dashboard, Input, Processing, Documents, Review, Reports, Settings.
- `features/` per modul; `features/input` hanya pratinjau file di memori browser; halaman Input memiliki field path dan tombol Scan yang nonaktif.
- `lib/api/client.ts`: `request()`, `ApiError` (membawa problem RFC 9457), `BackendUnreachableError`, timeout bawaan **5 detik**. Scan yang lama tidak boleh menjadi satu request sinkron dari UI.
- Komponen UI siap pakai: `data-table`, `description-list`, `field`, `notice`, `tabs`, `empty-state`, `status-dot`, `stat-tile`.

### 2.4 Test dan CI

- Backend: 57 fungsi test (sebagian diparametrisasi) pada 8 file, termasuk migrasi, lock, writer (paralel, kegagalan per tugas, crash), CLI, problem JSON, dan `docs/openapi.json` yang harus selalu sama dengan OpenAPI yang dihasilkan.
- Frontend: Vitest (13 test) dan Playwright (9 spec dengan API tiruan).
- CI `backend-tests.yml`: job backend (Ubuntu + Windows: pytest, lock test 10x), frontend (Node 22/24: lint, typecheck, test, build, e2e), windows-scripts (`check.ps1` termasuk ruff dan mypy strict), dan uv-managed Python.

### 2.5 Ketidaksesuaian dokumentasi dan implementasi

| # | Temuan | Dokumen | Implementasi | Usulan |
| --- | --- | --- | --- | --- |
| D-1 | Format `type` problem | API.md: `urn:dprs:problem:<code>` | `urn:dprs:problem:` + code huruf kecil dengan tanda hubung, mis. `not-found` | Selaraskan dokumen dengan kode (OQ-15) |
| D-2 | Log akses | API.md dan ARCHITECTURE §6.2: log akses mencatat templat path tanpa query string | `uvicorn.access` pada level WARNING; tidak ada log akses sama sekali | Tambah middleware log templat path di M3.2, atau catat bahwa log akses belum ada |
| D-3 | Asal SEP episode | DATABASE §2.3: `sep_origin` = `file_name`, `content`, `recap`, `manual` | DOCUMENT_STANDARD enum: `file_name`, `folder_name`, `content`, `recap`, `manual` | Putuskan apakah `folder_name` berlaku untuk SEP (OQ-14) |
| D-4 | Pembaca PDF | Modul Document Input membaca jumlah halaman | Tidak ada pustaka PDF di `pyproject.toml`/`uv.lock` | Tambah dependensi (OQ-03) |
| D-5 | Folder browser | API.md: `GET /fs/browse?path=` | ARCHITECTURE §6.2: path absolut sumber tidak pernah dikembalikan API | Bertentangan; perlu keputusan (OQ-05) |
| D-6 | Kode error kunci audit | API.md: `AUDIT_KEY_UNAVAILABLE` (503) | ARCHITECTURE §6.1: health `AUDIT_KEY_MISSING`, `AUDIT_KEY_MISMATCH`, `AUDIT_KEY_PERMISSIONS` | Tidak bertentangan: kode health vs kode penolakan; dijelaskan di bagian 7 |
| D-7 | Status proyek | PROJECT_STATUS baris 6: "Berikutnya: finalisasi PR #3" | PR #3 sudah di-merge (`bdff04e`) | Diperbarui saat commit pertama M3 |
| D-8 | Unhandled error | Pesan error tanpa nama file | `logger.exception` menulis traceback; di M3 traceback dapat memuat path atau nama file | Penyaring log (bagian 9) |
| D-9 | `run_id` | DATABASE §2.3: segmen dan penugasan mesin membawa `run_id` | `processing_runs` baru dibuat di M5 | Perlu keputusan (OQ-02) |

Penyelesaian setelah keputusan 2026-12-11: D-1 dokumen mengikuti kode (OQ-15); D-2 log akses templat path dibuat di M3.2; D-3 `folder_name` termasuk `sep_origin` (OQ-14); D-4 `pypdf` ditambahkan di M3.4 (OQ-03); D-5 `/fs/browse` tidak dibuat di M3 (OQ-05); D-6 dijelaskan di 7.5; D-7 PROJECT_STATUS diperbarui; D-8 filter log di M3.2; D-9 `processing_runs` dimajukan ke M3 (OQ-02).

## 3. Functional Requirements

Setiap kebutuhan diturunkan dari ADR-40…50 dan DATABASE §2.3–§2.14. Kode FR dipakai ulang di acceptance criteria (bagian 12).

### 3.1 Faskes dan pengajuan

| ID | Kebutuhan | Sumber |
| --- | --- | --- |
| FR-01 | Membuat dan melihat daftar faskes (`code` unik, `name`, `profile_id` default `default`). Faskes tidak dihapus bila sudah dirujuk pengajuan | DATABASE §2.3 |
| FR-02 | Membuat pengajuan dengan faskes, periode `YYYY-MM`, satu `claim_type` (`RI`/`RJ`, wajib), `kind`, catatan opsional | ADR-42 |
| FR-03 | Pengajuan `supplement`/`correction`/`resubmission` wajib merujuk minimal satu pengajuan induk lewat `submission_links`; `initial` tidak boleh punya induk. Induk boleh lebih dari satu dan boleh `closed` | ADR-41, §2.8 |
| FR-04 | Melihat daftar pengajuan (filter faskes, periode, jenis, status) dan detail pengajuan beserta induk, turunan, sumber, dan ringkasan hitungan | API.md |
| FR-05 | Status pengajuan: dibuat `open`; otomatis `in_review` dalam transaksi keputusan petugas pertama; `closed` terminal lewat penutupan. `draft` tidak dipakai di M3; tidak ada endpoint ubah status manual | ADR-42, DATABASE §2.14 (OQ-06) |
| FR-06 | Menutup pengajuan (`open` atau `in_review`) membutuhkan profil terpilih yang aktif dan kunci audit tersedia, menyimpan `closed_by_profile_id` dan `closed_at`, dan menulis audit event | §2.8 |
| FR-07 | Semua perubahan atas pengajuan `closed` dan isinya ditolak `409 SUBMISSION_CLOSED`, kecuali baca, snapshot, dan tautan dari pengajuan baru | §2.8 |

### 3.2 Sumber dan scan

| ID | Kebutuhan | Sumber |
| --- | --- | --- |
| FR-10 | Mendaftarkan folder lokal sebagai sumber pengajuan lewat **path teks** (tanpa folder browser). Path absolut disimpan setelah dinormalisasi (`resolve()`, perbandingan tanpa membedakan huruf besar di Windows) dan divalidasi ada, berupa folder, dapat dibaca; tidak pernah dikembalikan API. Path yang sama dalam satu pengajuan mengembalikan sumber yang ada; sumber bersarang (induk atau subfolder sumber yang ada) dalam satu pengajuan ditolak `SOURCE_PATH_INVALID` (`overlaps_existing`); path yang sama di pengajuan lain diperbolehkan | ARCH §6.2 (OQ-05, E-24) |
| FR-11 | Scan rekursif semua file `.pdf` (tidak peka huruf besar) di bawah sumber, termasuk subfolder bertingkat, oleh satu worker scan lokal (thread latar belakang, satu scan berjalan, sisanya antre). File tersembunyi/sistem dan file > 500 MB dilewati; symlink/junction tidak diikuti | ARCH §4 (OQ-01, OQ-20) |
| FR-12 | Setiap file dihitung SHA-256 dan ukurannya; konten dicari berdasarkan `sha256` lalu dipakai ulang atau dibuat `document_id` UUIDv7 baru | DOC_STD §1.3a |
| FR-13 | Setiap konten pada satu (`source_id`, `relative_path`) menjadi satu `document_location` dengan `file_name`, `size_bytes`, `mtime`, `first_seen_at`, `last_seen_at`, `is_present`, `run_id`; satu lokasi terkini per path | DOC_STD §1.3b, DATABASE §2.7 |
| FR-14 | Scan ulang: lokasi dengan `size`+`mtime` tetap memakai hash lama (kecuali hash ulang penuh diminta); isi berubah di path sama = baris lokasi baru dengan `replaces_location_id`, baris lama `is_present=false`; lokasi yang hilang menjadi `is_present=false` **hanya** setelah penelusuran lengkap | DOC_STD §1.3c–d (OQ-09) |
| FR-15 | Jumlah halaman dibaca lewat `PdfInspector` (`pypdf`) dengan soft timeout per file (bawaan) atau hard timeout di proses terpisah (mode `process`). File yang tidak dapat dibaca tetap terdaftar dengan `read_status=pending` dan `read_error_code`, tanpa membatalkan scan | ARCH §4.2 (OQ-03, OQ-10) |
| FR-16 | Kerangka `pages` dibuat satu baris per halaman bila `page_count` diketahui | §2.3 |
| FR-17 | Satu `document_segments` per dokumen (`page_from=1`, `page_to=page_count`, `origin=m3_whole_file`, `doc_type=null`) | Invarian 6 |
| FR-18 | Hasil scan menampilkan hitungan: file ditemukan, dokumen baru, dokumen dipakai ulang, lokasi baru, lokasi berubah, lokasi hilang, gagal dibaca, dilewati | – |
| FR-19 | Scan dapat dibatalkan: `queued` langsung `cancelled`; `running` menjadi `cancel_requested` lalu `cancelled` di titik aman berikutnya. Batch yang sudah dikomit tetap; lokasi hilang tidak ditandai. Backend mati saat scan → `interrupted` saat startup | DATABASE §2.13 |

### 3.3 Dugaan, episode, dan berkas

| ID | Kebutuhan | Sumber |
| --- | --- | --- |
| FR-20 | Dugaan dari nama file (nomor SEP) dan nama folder (kode faskes, jenis layanan) disimpan di `document_locations.hints` dengan `origin` per nilai | §2.7, invarian 6 |
| FR-21 | Dugaan jenis layanan atau faskes dari folder yang berbeda dengan pengajuan tampil sebagai peringatan; tidak mengubah pengajuan | ADR-42 |
| FR-22 | Untuk lokasi dengan tepat satu dugaan SEP, dibuat episode `sep_status=hint` (`sep_origin` = `file_name` atau `folder_name`) dan berkas (`claims`) di pengajuan itu. Episode `hint`/`none` tidak pernah dideduplikasi otomatis; dugaan identik hanya menghasilkan saran gabung | §2.9 (OQ-11, OQ-14) |
| FR-23 | Episode dipakai ulang otomatis hanya bila nomor SEP sama persis dengan episode `confirmed` | §2.9 |
| FR-24 | Segmen menerima penugasan mesin per pengajuan (`submission_id` wajib, `run_id`): `proposed` (`origin=file_name`, keyakinan rendah) ke berkas dugaannya, atau `unassigned` bila tidak ada dugaan SEP | §2.10, ADR-50 (OQ-07, OQ-08) |
| FR-25 | Dugaan SEP yang berbeda antar-lokasi untuk dokumen yang sama, atau lebih dari satu dugaan SEP pada satu nama file, menghasilkan peringatan dan penugasan `unassigned`; tidak dipilih otomatis | §2.7 (OQ-12) |

### 3.4 Profil, keputusan, dan audit

| ID | Kebutuhan | Sumber |
| --- | --- | --- |
| FR-30 | Membuat profil petugas (isian awal nama pengguna Windows, dapat diubah), memilih profil terpilih (disimpan server-side di `settings`), mengubah nama profil (diaudit tanpa nilai nama), menonaktifkan profil. Profil yang pernah dipakai tidak dihapus | ADR-46 (OQ-04, OQ-17) |
| FR-31 | Profil aktif tampil di header; pergantian profil diaudit | ADR-46 |
| FR-32 | Keputusan dan penutupan tanpa profil terpilih yang aktif, atau dengan `profile_id` yang berbeda dari profil terpilih, ditolak `409 PROFILE_REQUIRED`/`PROFILE_INACTIVE` | ADR-46 |
| FR-33 | Keputusan `confirm` atas penugasan usulan: satu transaksi berisi `review_decisions`, `decision_basis`, baris `segment_assignments` baru (`confirmed`, `submission_id` sama, `replaces_assignment_id`), dan `audit_events` dengan `decision_id` sama; keputusan pertama atas pengajuan mengubah status menjadi `in_review` di transaksi yang sama | §2.10, §2.14 |
| FR-34 | Keputusan `assign`: pindah ke berkas lain **di pengajuan yang sama** atau lepas menjadi `unassigned`, dengan pola transaksi yang sama, `origin=manual`, alasan opsional | §2.10, ADR-50 (OQ-18) |
| FR-35 | Keputusan `merge` episode: `review_decisions`, `decision_basis`, `episode_links` (`merged_into`), penugasan segmen baru ke berkas episode tujuan di pengajuan itu, audit event. Pembatalan = keputusan `merge` baru dengan `supersedes` + `episode_links` `merge_reverted` + penugasan baru yang mengembalikan segmen, diaudit | §2.9 (OQ-21) |
| FR-36 | Keputusan menyimpan `profile_id`, `profile_name_at_decision`, `submission_id`, dasar keputusan; keputusan basi ditolak `409 STALE_BASIS` | §2.11 |
| FR-37 | Audit event untuk: faskes dibuat, pengajuan dibuat/ditutup/berubah status, tautan dibuat, sumber didaftarkan, scan mulai/selesai, profil dibuat/diaktifkan/dinonaktifkan, keputusan, kunci dibuat/dirotasi/dinyatakan hilang, snapshot | ADR-45 |
| FR-38 | Kunci HMAC dibuat sekali (32 byte CSPRNG) di `keys/audit-hmac-v1.key`; sidik di `audit_key_versions`; tindakan yang menulis HMAC ditolak `503 AUDIT_KEY_UNAVAILABLE` bila kunci aktif hilang atau tidak cocok | ARCH §6.1 |
| FR-39 | CLI cadangan kunci terpisah dari backup database | ARCH §6.1 |

### 3.5 Tampilan

| ID | Kebutuhan |
| --- | --- |
| FR-40 | Daftar dokumen per pengajuan dengan filter status baca dan pencarian nama file (di lokasi) |
| FR-41 | Detail dokumen: atribut konten, semua lokasi (nama file, path relatif, hadir/hilang, dugaan), segmen, penugasan aktif dan riwayatnya |
| FR-42 | Daftar berkas klaim per pengajuan dengan episode, status SEP, jumlah segmen, status penugasan |
| FR-43 | Membuka PDF sumber (`GET /documents/{id}/file`) hanya setelah verifikasi integritas: ukuran dan SHA-256 file saat ini sama dengan `documents`; `409 SOURCE_CHANGED` bila berubah, `410 SOURCE_MISSING` bila tidak ada lokasi hadir (DOC_STD §1.3e) |

## 4. Non-Functional Requirements

| ID | Kebutuhan | Ukuran yang dapat diuji |
| --- | --- | --- |
| NFR-01 | Lokal saja | Bind `127.0.0.1`; tidak ada panggilan jaringan keluar (test memblok socket keluar selama scan) |
| NFR-02 | Satu jalur tulis | Semua `INSERT`/`UPDATE` M3 lewat `DatabaseWriter`; test statis memastikan repository tulis hanya dipanggil dari fungsi writer |
| NFR-03 | Konsistensi identitas | 0 kasus satu `sha256` dengan dua `document_id` setelah scan paralel dua sumber dengan konten sama |
| NFR-04 | Kinerja scan | Target awal disetujui (OQ-23): scan ulang 5.000 PDF tanpa perubahan selesai < 60 detik di laptop user (tanpa hash ulang); scan pertama dibatasi kecepatan baca disk. Diverifikasi di Windows acceptance |
| NFR-05 | UI tetap responsif | Tidak ada request UI yang menunggu scan lebih dari 5 detik; kemajuan dibaca lewat polling |
| NFR-06 | Memori | Hash dihitung streaming per blok 1 MiB; tidak ada file utuh di memori |
| NFR-07 | Keandalan | Scan yang terputus (backend mati) tidak meninggalkan dokumen tanpa lokasi atau segmen tanpa dokumen; scan berikutnya melanjutkan dengan benar |
| NFR-08 | Read-only terhadap sumber | DPRS tidak menulis, memindah, atau menghapus file di folder sumber (test membandingkan daftar file dan mtime sebelum dan sesudah) |
| NFR-09 | Privasi | 0 kemunculan nama file, path relatif, atau nomor SEP sintetis di `logs/dprs.log`, `audit_events`, dan body error pada suite test M3 |
| NFR-10 | Windows tanpa Administrator | Seluruh M3, termasuk ACL kunci, berjalan dengan akun user biasa |
| NFR-11 | Kompatibilitas migrasi | DB M1 dengan data → skema M3 tanpa kehilangan `instance_id` dan `settings` |
| NFR-12 | Kualitas kode | ruff, mypy strict, pytest, lint, typecheck, Vitest, Playwright lulus di CI 6/6 |

## 5. End-to-End Workflow

Alur di bawah dimulai dari petugas membuka DPRS sampai dokumen terdaftar tampil di UI. Langkah 6 sampai 11 berjalan di worker scan lokal; UI membaca kemajuan lewat polling.

1. **Profil.** UI memanggil `GET /reviewer-profiles` (berisi `current_profile_id` dari `settings`). Bila belum ada profil terpilih, header menampilkan "Pilih profil" dan UI menawarkan pembuatan profil dengan isian awal nama pengguna Windows. Membuat, memilih, mengubah nama, atau menonaktifkan profil menulis audit event.
2. **Faskes.** Petugas memilih faskes dari `GET /facilities` atau membuatnya (`POST /facilities`).
3. **Pengajuan.** Petugas mengisi form (faskes, periode, jenis RI/RJ, jenis pengajuan, induk bila bukan `initial`). `POST /submissions` menulis `claim_submissions` (status `open`), `submission_links`, dan audit event dalam satu transaksi. Tombol simpan nonaktif selama permintaan berjalan (tanpa `Idempotency-Key`).
4. **Sumber.** Petugas mengetik atau menempel path folder absolut. `POST /submissions/{id}/sources` memvalidasi path di sisi server, menyimpan `sources`, menulis audit event tanpa path, dan mengembalikan `source_id` + `label`.
5. **Minta scan.** `POST /sources/{id}/scans` membuat `processing_runs` (`m3_scanner`) dan `source_scans` (`queued`) lalu mengembalikan `202` dengan `scan_id`. Bila sumber itu sudah punya scan `queued`/`running`/`cancel_requested`, scan itu dikembalikan.
6. **Antrean.** Worker scan lokal (satu thread dalam proses backend) mengambil scan `queued` tertua dan mengubahnya menjadi `running`.
7. **Penelusuran.** Worker menelusuri folder rekursif tanpa mengikuti symlink/junction, melewati file tersembunyi/sistem dan file > 500 MB, mengumpulkan path relatif, ukuran, dan mtime file `.pdf`.
8. **Hash dan baca.** Untuk file baru atau berubah: SHA-256 streaming (blok 1 MiB), cek `%PDF-`, lalu jumlah halaman lewat `PdfInspector` dengan batas waktu (ARCHITECTURE §4.2). Semua langkah ini di luar writer. Worker memeriksa permintaan batal di antara file.
9. **Registrasi per batch.** Setiap batch (mis. 100 file) adalah satu tugas writer: get-or-create `documents` berdasarkan `sha256`; lokasi (baris baru, pembaruan `last_seen_at`, atau baris pengganti dengan `replaces_location_id`); `pages` dan segmen `m3_whole_file` untuk dokumen baru yang jumlah halamannya diketahui; dugaan; episode `hint`; berkas; penugasan mesin per (segmen, pengajuan) bila belum ada. Satu batch = satu transaksi; status pengajuan dicek di dalamnya.
10. **Lokasi hilang.** Hanya bila penelusuran lengkap: lokasi terkini sumber ini yang tidak ditemukan ditandai `is_present=false` dalam satu tugas writer.
11. **Selesai.** Status scan menjadi `completed`, `completed_with_errors`, `failed`, atau `cancelled`; hitungan disimpan; `processing_runs.finished_at` diisi; audit event `scan.finished` hanya berisi status dan hitungan.
12. **Hasil scan di UI.** UI melakukan polling `GET /scans/{id}` setiap 1 detik sampai status akhir, lalu menampilkan ringkasan dan tautan ke daftar dokumen dan berkas. Tombol "Batalkan" tersedia selama `queued`/`running`.
13. **Dokumen dan berkas.** `GET /documents?submission_id=` dan `GET /submissions/{id}/claims` menampilkan dokumen, lokasi, berkas dugaan, saran gabung, dan peringatan.
14. **Keputusan.** Petugas mengonfirmasi, memindahkan, atau melepas penugasan, atau menggabungkan episode (`POST /decisions`). Setiap keputusan = satu transaksi keputusan + penugasan/tautan + audit; keputusan pertama mengubah pengajuan menjadi `in_review` di transaksi yang sama.
15. **Penutupan.** Petugas menutup pengajuan (`POST /submissions/{id}/close`). Setelah itu semua perubahan ditolak `409 SUBMISSION_CLOSED`; koreksi berupa pengajuan baru yang menautkan ke pengajuan ini.

Cabang penting dalam langkah 9:

| Kondisi | Hasil |
| --- | --- |
| `sha256` sudah ada (dari sumber atau pengajuan mana pun) | `document_id` lama dipakai; tidak membuat segmen baru; lokasi baru dibuat; penugasan mesin baru dibuat untuk pengajuan ini bila segmen belum punya penugasan di pengajuan ini (ADR-50) |
| Path sama, `size`/`mtime` sama | Hash lama dipakai; hanya `last_seen_at` dan `is_present=true` lokasi terkini diperbarui |
| Path sama, `mtime` berubah, isi sama | `mtime` dan `last_seen_at` lokasi terkini diperbarui; tidak ada baris baru |
| Path sama, isi berubah | Lokasi terkini `is_present=false`; baris lokasi baru untuk konten baru dengan `replaces_location_id`; dokumen lama, segmen, dan penugasannya tetap (OQ-09) |
| Pengajuan menjadi `closed` di tengah scan | Batch berikutnya ditolak di writer; scan berhenti `failed` dengan `SUBMISSION_CLOSED`; batch yang sudah dikomit tetap |
| Pembatalan diminta | Batch berjalan selesai atomik; scan `cancelled`; lokasi hilang tidak ditandai |
| PDF tidak dapat dibaca atau melewati batas waktu | Dokumen terdaftar (sha256, ukuran), `page_count=null`, `read_status=pending`, `read_error_code`; tanpa halaman dan segmen (OQ-10) |
| Tepat satu dugaan SEP | Episode `hint` + berkas + penugasan `proposed` |
| Tidak ada dugaan SEP | Penugasan `unassigned` dengan `run_id` (OQ-08) |
| Lebih dari satu dugaan SEP, atau dugaan berbeda antar-lokasi di pengajuan yang sama | Penugasan `unassigned` + peringatan; tidak ada episode yang dipilih (OQ-12) |

## 6. Database Design

M3 menambah 19 tabel lewat satu migrasi baru `0002_claim_submission_foundation.sql`: 17 tabel dari DATABASE §2.3 ditambah `processing_runs` (dimajukan dari M5, OQ-02) dan `source_scans` (baru, OQ-01). Tabel M1 tidak diubah strukturnya; M3 hanya menambah baris `settings` (`reviewer.current_profile_id`).

### 6.1 Entitas, kunci, dan constraint

Semua ID bertipe `UUID` (UUIDv7 dari `new_id()`), waktu `TIMESTAMPTZ`, enum `VARCHAR` + `CHECK`. Kolom yang dapat berubah sengaja tidak diberi index (lihat 6.4).

| Tabel | PK | FK (dideklarasikan) | Unique / index | Dapat berubah? |
| --- | --- | --- | --- | --- |
| `facilities` | `facility_id` | – | UNIQUE(`code`) | Tidak di M3 (nama faskes tidak diubah, OQ-17) |
| `claim_submissions` | `submission_id` | `facility_id` | index(`facility_id`, `period`) | Ya: `status`, `closed_at`, `closed_by_profile_id`, `note` |
| `submission_links` | (`from_submission_id`, `to_submission_id`, `kind`) | keduanya → `claim_submissions` | index(`to_submission_id`) | Tidak (append-only) |
| `reviewer_profiles` | `profile_id` | – | – | Ya: `is_active`, `display_name` (diaudit, OQ-17) |
| `audit_key_versions` | `key_version` | – | UNIQUE(`fingerprint`) | Ya: `status`, `retired_at` |
| `processing_runs` | `run_id` | – | – | Ya: `finished_at` |
| `sources` | `source_id` | `submission_id` | index(`submission_id`) | Tidak |
| `source_scans` | `scan_id` | (`source_id`, `submission_id`) → `sources` (FK komposit), `run_id` | index(`source_id`) | Ya: `status`, `started_at`, `finished_at`, `cancel_requested_at`, hitungan, `error_code` |
| `documents` | `document_id` | – | UNIQUE(`sha256`) | Tidak di M3 (kolom M5 diisi kemudian). Tanpa kolom `supersedes` (OQ-09) |
| `document_locations` | `location_id` | `source_id`, `document_id`, `run_id` (wajib, run scan yang membuat baris) | index(`source_id`, `relative_path`), index(`document_id`), UNIQUE(`replaces_location_id`) | Ya, terbatas: `last_seen_at`, `is_present`, `mtime`. `document_id`, `source_id`, `relative_path`, `file_name`, `replaces_location_id`, `run_id` tetap |
| `pages` | (`document_id`, `page_no`) | `document_id` | – | Tidak di M3 |
| `document_segments` | `segment_id` | `document_id` | index(`document_id`) | Ya: `is_current` (baru dipakai M6) |
| `episodes` | `episode_id` | – | index(`sep_number`) | Tidak di M3 |
| `episode_links` | (`from_episode_id`, `to_episode_id`, `decision_id`) | episode, keputusan | – | Tidak (append-only) |
| `claims` | `claim_id` | `submission_id`, `episode_id` | UNIQUE(`submission_id`, `episode_id`), UNIQUE(`claim_id`, `submission_id`) (target FK komposit) | Tidak di M3 (`recap_row_id` diisi M4) |
| `segment_assignments` | `assignment_id` | `segment_id`, `submission_id`, `run_id`; (`claim_id`, `submission_id`) → `claims` bila spike lulus | index(`segment_id`, `submission_id`), UNIQUE(`replaces_assignment_id`) | Tidak (append-only) |
| `review_decisions` | `decision_id` | `profile_id`, `submission_id` | index(`target_type`, `target_id`) | Tidak (append-only) |
| `decision_basis` | (`decision_id`, `basis_type`, `basis_id`) | `decision_id` | – | Tidak (append-only) |
| `audit_events` | `event_id` | – (sengaja tanpa FK agar audit tidak pernah gagal karena urutan) | index(`entity_type`, `entity_id`), index(`submission_id`) | Tidak (append-only) |

CHECK yang wajib:

- `claim_submissions`: `period` cocok `^\d{4}-(0[1-9]|1[0-2])$`; `claim_type IN ('RI','RJ')`; `status='closed'` ⇔ `closed_at` dan `closed_by_profile_id` tidak null.
- `submission_links`: `from_submission_id <> to_submission_id`.
- `segment_assignments`: `submission_id` NOT NULL; tepat satu dari `run_id`/`decision_id` terisi; `status='unassigned'` ⇔ `claim_id IS NULL`; `confidence` null atau `BETWEEN 0 AND 1`.
- `document_locations`: `replaces_location_id <> location_id`.
- `source_scans`: `status` dalam delapan nilai DATABASE §2.13.
- `document_segments`: `1 <= page_from <= page_to`.
- `audit_events`: `hmac_key_version` terisi bila salah satu kolom HMAC terisi.

Kolom `source_scans`: `scan_id`, `source_id`, `submission_id`, `run_id`, `status` (`queued`, `running`, `cancel_requested`, `completed`, `completed_with_errors`, `failed`, `cancelled`, `interrupted`), `full_rehash`, `requested_at`, `started_at`, `finished_at`, `cancel_requested_at`, `files_seen`, `documents_new`, `documents_reused`, `locations_new`, `locations_changed`, `locations_missing`, `files_unreadable`, `files_skipped`, `error_code`. Tidak ada path atau nama file.

Kolom `processing_runs` (sama dengan rancangan M5): `run_id`, `component` (`m3_scanner`), `component_version`, `rule_set_ids` (null di M3), `settings` JSON (versi pola dugaan nama file/folder, batas scan, mode dan batas waktu `PdfInspector`), `started_at`, `finished_at`.

### 6.2 Aturan append-only

- Repository untuk `submission_links`, `episode_links`, `segment_assignments`, `review_decisions`, `decision_basis`, `audit_events` hanya mengekspor fungsi `insert_*` dan `select_*`.
- Test statis memindai `app/` dan gagal bila ada `UPDATE` atau `DELETE` yang menyebut tabel-tabel tersebut, serta bila ada `DELETE` atas tabel M3 mana pun (tidak ada penghapusan di M3).
- `claim_submissions`, `sources`, `documents`, `document_locations`, `episodes`, `claims`, `document_segments`, `processing_runs`, `source_scans` tidak pernah dihapus. Satu-satunya `UPDATE` yang diizinkan tercantum di kolom "Dapat berubah?" di atas, dan setiap fungsi update memeriksa status pengajuan di transaksi yang sama.
- **Penugasan aktif per (`segment_id`, `submission_id`)** (ADR-50): baris dengan pasangan itu yang tidak dirujuk `replaces_assignment_id` baris lain. UNIQUE(`replaces_assignment_id`) **tidak** mencegah dua baris awal untuk pasangan yang sama, sehingga invarian dijamin writer (DATABASE §2.10): (1) satu fungsi repository `append_assignment` sebagai satu-satunya jalur insert, dipanggil di dalam tugas `DatabaseWriter`; (2) baca penugasan aktif dan insert dalam transaksi writer yang sama; (3) baris awal hanya bila pasangan belum punya baris apa pun, sehingga scan ulang tidak membuat usulan baru; (4) baris pengganti wajib merujuk kepala rantai pasangan yang sama, bila tidak `STALE_BASIS`/`DECISION_INVALID`; (5) UNIQUE sebagai pengaman percabangan. Berlaku untuk `proposed`, `confirmed`, dan `unassigned`.
- **Berkas dari pengajuan yang sama:** writer menolak penugasan bila `claims.submission_id` ≠ `submission_id` penugasan (`DECISION_INVALID`), dan test integrasi membuktikannya. FK komposit dideklarasikan hanya bila spike M3.2 membuktikan DuckDB 2.0.1 menangani `claim_id` null dengan benar.
- **Satu rantai dan satu lokasi terkini per path** (DATABASE §2.7): UNIQUE(`replaces_location_id`) tidak mencegah dua baris awal untuk satu path, sehingga writer menegakkan pola yang sama: satu fungsi insert lokasi, baca kepala rantai dan insert dalam satu transaksi, baris awal hanya bila path belum punya baris, pengganti wajib merujuk kepala rantai terkini. Hilang lalu muncul dengan konten sama → kepala rantai diaktifkan kembali; konten berbeda → baris pengganti baru.

### 6.3 Transaksi dan konsistensi

| Operasi | Isi satu transaksi writer | Pemeriksaan di dalam transaksi |
| --- | --- | --- |
| Buat pengajuan | `claim_submissions` + `submission_links` + `audit_events` | Faskes ada; induk ada; aturan `kind` vs induk |
| Daftarkan sumber | `sources` + `audit_events` | Pengajuan tidak `closed` |
| Minta scan | `processing_runs` + `source_scans` + `audit_events` | Pengajuan tidak `closed`; tidak ada scan aktif untuk sumber itu |
| Batch scan | `documents` (get-or-create) + `document_locations` (baru/terkini/pengganti) + `pages` + `document_segments` + `episodes` + `claims` + `segment_assignments` (per pengajuan) | Pengajuan tidak `closed`; scan belum dibatalkan; `sha256` dan lokasi terkini dibaca ulang di dalam transaksi |
| Batalkan scan | `UPDATE source_scans` + `audit_events` | Status `queued` atau `running` |
| Tandai lokasi hilang | `UPDATE document_locations` | Pengajuan tidak `closed` |
| Keputusan penugasan | `review_decisions` + `decision_basis` + `segment_assignments` + `audit_events` (+ `UPDATE claim_submissions` ke `in_review` bila keputusan pertama) | Profil terpilih aktif; kunci audit siap; pengajuan tidak `closed`; penugasan yang digantikan masih aktif untuk pasangan yang sama; berkas tujuan di pengajuan yang sama |
| Gabung episode | `review_decisions` + `decision_basis` + `episode_links` + N `segment_assignments` + audit | Sama, plus kedua episode belum digabung |
| Tutup pengajuan | `UPDATE claim_submissions` + `audit_events` | Profil aktif; kunci siap; status belum `closed` |

Karena writer dapat mengulang tugas setelah `ROLLBACK` grup, setiap fungsi tugas membuat ID-nya **sebelum** dikirim ke writer (ID ditetapkan pemanggil), sehingga pengulangan menghasilkan baris yang sama, bukan duplikat.

### 6.4 Catatan khusus DuckDB 2.0.1

- Tanpa trigger: append-only ditegakkan di repository dan test.
- Tanpa `ON DELETE CASCADE`: tidak relevan karena M3 tidak menghapus.
- Index/PK/UNIQUE membuat tipe kolom tidak dapat di-ALTER; kolom yang mungkin berubah tipe di masa depan tidak diberi index.
- `UPDATE` pada kolom yang ber-index atau menjadi FK berisiko pada DuckDB. Rancangan menjaga semua kolom yang dapat berubah tetap tanpa index dan tanpa FK yang dideklarasikan; dengan keputusan OQ-09, `document_locations.document_id` tidak pernah di-update. Spike test M3.2 memverifikasi: `UPDATE` kolom tanpa index pada tabel yang memiliki index lain, UNIQUE dengan banyak `NULL` (`replaces_location_id`, `replaces_assignment_id`), dan FK komposit dengan kolom nullable.
- FK ke tabel append-only dideklarasikan hanya bila kolomnya tidak pernah diubah.

### 6.5 Strategi migrasi dari M1

1. Satu file `0002_claim_submission_foundation.sql` membuat semua tabel M3 (termasuk kolom nullable untuk M4–M9 yang sudah tercantum di §2.3, mis. `claims.recap_row_id`, `review_decisions.basis_run_id`, `bulk_action_id`).
2. Hook Python versi 2: tidak ada (kunci HMAC dibuat saat startup, bukan di migrasi, karena migrasi tidak boleh membuat file).
3. Runner yang ada membuat backup `before-0002` otomatis karena DB M1 sudah berisi skema.
4. Test migrasi: DB kosong → v2; DB v1 dengan `instance_id` dan `settings` → v2 tanpa perubahan data; idempoten; migrasi gagal di tengah → rollback ke v1.
5. `docs/openapi.json` diperbarui setiap slice yang menambah endpoint.

### 6.6 Error dan rollback

- Kegagalan di dalam tugas writer membatalkan seluruh transaksi tugas itu; writer mengulang tugas lain dalam grup secara terpisah (perilaku M1 yang sudah diuji).
- Error domain (`SUBMISSION_CLOSED`, `STALE_BASIS`, `PROFILE_REQUIRED`, `AUDIT_KEY_UNAVAILABLE`) dilempar sebagai `DPRSError` dari dalam fungsi writer sehingga transaksi dibatalkan, lalu diterjemahkan ke problem JSON.
- Kegagalan batch scan: batch itu dibatalkan, scan dicatat `completed_with_errors` atau `failed` tergantung kode, batch sebelumnya tetap. Scan ulang memperbaiki sisanya karena operasi batch idempoten (get-or-create, upsert lokasi).
- Backend mati di tengah scan: saat startup, scan `queued`, `running`, atau `cancel_requested` diubah menjadi `interrupted` dan dapat dijalankan ulang; tidak ada pekerjaan otomatis saat startup.
- Pembatalan: batch yang sudah dikomit tetap (tidak dihapus); scan berikutnya idempoten dan melengkapi sisanya (DATABASE §2.13).
- Kunci HMAC dibuat di luar writer: file ditulis atomik lebih dulu, lalu sidiknya didaftarkan lewat writer. Bila langkah kedua gagal, file kunci tanpa baris DB dicocokkan ulang saat startup berikutnya, bukan dibuat ulang.

## 7. API Contract

Semua endpoint di bawah `/api/v1`, JSON `snake_case`, error RFC 9457. Semua endpoint di bawah tercantum di API.md v0.4.

### 7.1 Konvensi M3

- **Pagination:** `?limit=` (default 50, maksimum 200) dan `?cursor=` opaque (base64url dari kunci urut + ID terakhir). Respons `{ "items": [...], "next_cursor": null | "..." }`. Urutan bawaan: terbaru dulu berdasarkan UUIDv7.
- **Validasi:** ID path divalidasi UUIDv7 (`InvalidIdError` 400). Body divalidasi Pydantic (422 `VALIDATION_ERROR`). Pesan validasi tidak menggemakan nilai input (field `input` Pydantic tidak dikirim, seperti M1).
- **Profil:** endpoint yang menulis keputusan atau menutup pengajuan menerima `profile_id` di body dan memverifikasi bahwa profil itu ada, aktif, dan sama dengan profil terpilih yang disimpan server-side di `settings` (`reviewer.current_profile_id`, OQ-04).
- **Idempotensi:** tanpa header `Idempotency-Key` di M3 (OQ-16); lihat 7.4.
- **Privasi:** respons boleh memuat `file_name`, `relative_path`, dan dugaan SEP (UI lokal). Body error tidak pernah memuatnya.

### 7.2 Endpoint

| Method & path | Request | Respons sukses | Error utama |
| --- | --- | --- | --- |
| `GET /reviewer-profiles` | – | 200 `{items, current_profile_id}` | – |
| `POST /reviewer-profiles` | `{display_name}` (1–80 karakter, dipangkas) | 201 profil | 422 |
| `POST /reviewer-profiles/{id}/activate` | – | 200 profil, menjadi profil terpilih | 404, 409 `PROFILE_INACTIVE` |
| `PATCH /reviewer-profiles/{id}` | `{display_name, profile_id}` (pelaku) | 200; audit `profile.renamed` dengan `field_key=display_name`, tanpa nilai | 404, 422 |
| `POST /reviewer-profiles/{id}/deactivate` | `{profile_id}` pelaku | 200; bila profil itu terpilih, pilihan dikosongkan | 404 |
| `GET /system/defaults` | – | 200 `{suggested_display_name}` (nama pengguna OS, hanya untuk isian awal) | – |
| `GET /facilities` | `limit`, `cursor`, `q` | 200 daftar | – |
| `POST /facilities` | `{code, name, profile_id?}` | 201 | 409 `FACILITY_CODE_EXISTS`, 422 |
| `GET /submissions` | `facility_id`, `period`, `claim_type`, `status`, `limit`, `cursor` | 200 daftar ringkas + hitungan | 422 |
| `POST /submissions` | `{facility_id, period, claim_type, kind, parents:[{submission_id, kind}], note?}` | 201 + header `Location`; status `open` | 404 faskes/induk, 422 `INVALID_SUBMISSION_LINK` |
| `GET /submissions/{id}` | – | 200 detail: atribut, `parents[]`, `children[]`, `sources[]` (tanpa path), hitungan dokumen/berkas/penugasan per status, scan terakhir | 404 |
| `POST /submissions/{id}/close` | `{profile_id, reason?}` | 200 | 409 `SUBMISSION_CLOSED`, `PROFILE_REQUIRED`; 503 `AUDIT_KEY_UNAVAILABLE` |
| `POST /submissions/{id}/sources` | `{path, label?}` | 201 `{source_id, label, registered_at}`; 200 bila path yang sama sudah terdaftar di pengajuan ini | 409 `SUBMISSION_CLOSED`; 422 `SOURCE_PATH_INVALID` |
| `GET /submissions/{id}/sources` | – | 200 daftar (label, jumlah lokasi, `is_reachable`, scan terakhir) | 404 |
| `POST /sources/{id}/scans` | `{full_rehash: false}` | 202 `{scan_id, status: "queued"}`; scan aktif (`queued`/`running`/`cancel_requested`) sumber itu dikembalikan apa adanya | 409 `SUBMISSION_CLOSED`, `SOURCE_UNAVAILABLE` |
| `GET /scans/{scan_id}` | – | 200 status (DATABASE §2.13), hitungan, `error_code`, waktu | 404 |
| `POST /scans/{scan_id}/cancel` | – | 200: `queued` → `cancelled`; `running` → `cancel_requested`; `cancel_requested`/`cancelled` dikembalikan apa adanya | 404, 409 `SCAN_NOT_CANCELLABLE` (status akhir lain) |
| `GET /submissions/{id}/scans` | `limit`, `cursor` | 200 riwayat scan | 404 |
| `GET /documents` | `submission_id`, `source_id`, `read_status`, `is_present`, `has_warning`, `q` (nama file), `limit`, `cursor` | 200 daftar dokumen + lokasi yang cocok | 422 |
| `GET /documents/{id}` | `submission_id?` (menyaring lokasi dan penugasan) | 200 `dprs.document/1`: `file`, `locations[]`, `segments[]` + penugasan aktif, `warnings[]` | 404 |
| `GET /documents/{id}/file` | header `Range` opsional | 200/206 `application/pdf` setelah verifikasi ukuran + SHA-256 seluruh file **pada handle yang dipakai untuk mengirim, di setiap respons**, tanpa cache (DOC_STD §1.3e); `Content-Disposition: inline; filename="<document_id>.pdf"` | 410 `SOURCE_MISSING`, 409 `SOURCE_CHANGED`, 416 `RANGE_NOT_SATISFIABLE` |
| `GET /documents/{id}/segments` | `submission_id?` | 200 segmen + penugasan aktif dan riwayat per pengajuan | 404 |
| `GET /submissions/{id}/claims` | `sep_status`, `assignment_status`, `limit`, `cursor` | 200 berkas: `claim_id`, episode (`sep_number`, `sep_status`), jumlah segmen per status, `final_status=unreviewed` | 404 |
| `GET /claims/{id}` | – | 200 berkas, episode, tautan episode, segmen dan riwayat penugasan, keputusan | 404 |
| `POST /decisions` | lihat 7.3 | 201 `{decision_id, created:{assignment_ids, episode_link?}, audit_event_ids}` | 409 `PROFILE_REQUIRED`, `STALE_BASIS`, `SUBMISSION_CLOSED`; 422 `DECISION_INVALID`; 503 `AUDIT_KEY_UNAVAILABLE` |
| `GET /decisions` | `target_type`, `target_id`, `submission_id`, `limit`, `cursor` | 200 | 422 |
| `GET /audit-events` | `entity_type`, `entity_id`, `submission_id`, `action`, `limit`, `cursor` | 200 (hanya ID, kode, HMAC, versi kunci) | 422 |

Tidak ada `GET /fs/browse` di M3 (OQ-05) dan tidak ada endpoint ubah status manual (OQ-06).

### 7.3 Body `POST /decisions` (M3)

```json
{
  "profile_id": "<uuid>",
  "action": "confirm | assign | merge",
  "target": { "type": "segment_assignment | segment | episode", "id": "<uuid>" },
  "submission_id": "<uuid>",
  "decided_value": { "claim_id": "<uuid> | null", "into_episode_id": "<uuid>", "revert": false },
  "supersedes": "<decision_id> | null",
  "basis": [ { "type": "assignment | episode | segment", "id": "<uuid>", "run_id": "<uuid> | null" } ],
  "reason": "opsional, maks 500 karakter"
}
```

| Aksi | Target | `decided_value` | Basis wajib | Efek |
| --- | --- | --- | --- | --- |
| `confirm` | penugasan aktif `proposed` | – | penugasan itu | Penugasan baru `confirmed`, `claim_id` sama, `origin` disalin |
| `assign` | penugasan aktif (pasangan segmen + pengajuan) | `claim_id` (berkas di pengajuan yang sama) atau `null` | penugasan itu | Penugasan baru `confirmed` ke berkas lain (`origin=manual`) atau `unassigned`; alasan opsional |
| `merge` | episode asal | `into_episode_id` | kedua episode | `episode_links merged_into` + penugasan baru untuk setiap segmen aktif berkas asal **di pengajuan ini** ke berkas episode tujuan (dibuat bila belum ada) |
| `merge` (pembatalan) | episode asal | `revert: true`, `supersedes` = keputusan merge | keputusan merge + kedua episode | `episode_links merge_reverted` + penugasan baru yang mengembalikan segmen ke berkas episode asal; keputusan lama tidak diubah (OQ-21) |

`STALE_BASIS` dikembalikan bila penugasan target bukan lagi penugasan aktif untuk pasangan (`segment_id`, `submission_id`)-nya, atau episode sudah digabung/belum digabung sesuai aksi. `DECISION_INVALID` bila berkas tujuan berada di pengajuan lain (ADR-50). Keputusan pertama atas pengajuan `open` mengubahnya menjadi `in_review` di transaksi yang sama. Respons menyertakan `current_assignment_id` agar UI dapat memuat ulang.

### 7.4 Idempotensi

| Operasi | Mekanisme | Hasil pengulangan |
| --- | --- | --- |
| `POST /facilities` | `code` unik | 409 `FACILITY_CODE_EXISTS` dengan `facility_id` yang ada |
| `POST /submissions` | Tanpa `Idempotency-Key` (OQ-16). Perlindungan UI: tombol Simpan nonaktif dan form terkunci selama permintaan; batas waktu klien untuk permintaan tulis 30 detik (bukan 5 detik bawaan baca); sebelum mengirim, UI memeriksa `GET /submissions?facility_id&period&claim_type` dan menampilkan peringatan bila sudah ada pengajuan tidak `closed` dengan kombinasi yang sama | Bila permintaan timeout atau koneksi putus, hasilnya **tidak pasti**: UI tidak mengirim ulang otomatis, menampilkan "Status penyimpanan tidak pasti", memuat ulang daftar pengajuan dengan filter yang sama, dan menyorot pengajuan yang dibuat dalam 5 menit terakhir. Petugas memilih "Buka pengajuan ini" atau "Tetap buat baru". Duplikat yang telanjur dibuat tidak dihapus; petugas menutupnya dengan catatan |
| `POST /submissions/{id}/sources` | Path ternormalisasi unik per pengajuan | 200 dengan sumber yang ada |
| `POST /sources/{id}/scans` | Paling banyak satu scan aktif per sumber | 202 dengan scan yang sedang berjalan |
| `POST /decisions` | Konkurensi optimistis lewat basis | Pengulangan setelah sukses → 409 `STALE_BASIS` + `current_assignment_id` (UI menganggapnya sudah tersimpan bila penugasan aktif sama dengan yang diminta) |
| `POST /submissions/{id}/close` | Status | Pengulangan → 409 `SUBMISSION_CLOSED` |
| `POST /scans/{id}/cancel` | Status | Pengulangan → 200 dengan status saat ini |
| `POST /reviewer-profiles/{id}/activate` | Status | 200 tanpa audit event baru bila sudah terpilih |

### 7.5 Kode error M3

| Code | HTTP | Kapan | `detail` (contoh, tanpa identitas) |
| --- | --- | --- | --- |
| `VALIDATION_ERROR` | 422 | Body/query tidak valid | Daftar `loc` + `msg` |
| `INVALID_ID` | 400 | ID path bukan UUIDv7 | – |
| `NOT_FOUND` | 404 | Entitas tidak ada | "Submission not found" + `submission_id` |
| `FACILITY_CODE_EXISTS` | 409 | Kode faskes sudah ada | + `facility_id` |
| `INVALID_SUBMISSION_LINK` | 422 | `kind` dan induk tidak cocok, tautan ke diri sendiri | – |
| `SUBMISSION_CLOSED` | 409 | Perubahan atas pengajuan tertutup | + `submission_id` |
| `PROFILE_REQUIRED` | 409 | Tidak ada profil terpilih atau `profile_id` tidak sama | – |
| `PROFILE_INACTIVE` | 409 | Profil nonaktif | + `profile_id` |
| `STALE_BASIS` | 409 | Dasar keputusan bukan keadaan terkini | + `current_assignment_id` |
| `DECISION_INVALID` | 422 | Aksi/target/nilai tidak cocok, berkas tujuan di pengajuan lain | – |
| `SOURCE_PATH_INVALID` | 422 | Path tidak ada, bukan folder, tidak dapat dibaca, relatif, tumpang tindih | "Folder cannot be used" + `reason` kode (`not_found`, `not_directory`, `not_readable`, `not_absolute`, `overlaps_existing`); path tidak digemakan |
| `SOURCE_UNAVAILABLE` | 409 | Folder sumber tidak dapat diakses saat scan diminta | + `source_id` |
| `SCAN_NOT_CANCELLABLE` | 409 | Scan sudah berstatus akhir selain `cancelled` | + `scan_id`, `scan_status` (nama difinalkan di M3.2 agar tidak bertabrakan dengan `status` HTTP RFC 9457) |
| `SOURCE_MISSING` | 410 | Tidak ada lokasi yang hadir untuk dokumen | + `document_id` |
| `SOURCE_CHANGED` | 409 | Ukuran atau SHA-256 semua lokasi hadir berbeda dari konten terdaftar | + `location_id` |
| `RANGE_NOT_SATISFIABLE` | 416 | Header `Range` di luar ukuran file | – |
| `AUDIT_KEY_UNAVAILABLE` | 503 | Kunci aktif hilang/tidak cocok saat keputusan atau penutupan (scan tetap berjalan, OQ-13) | + `reason` (`missing`, `mismatch`) |
| `INTERNAL_ERROR` | 500 | Tak terduga | Tanpa detail |

Health (`GET /health`) menambah komponen `audit_key` dengan status `ok`/`degraded` dan code `AUDIT_KEY_MISSING`, `AUDIT_KEY_MISMATCH`, atau `AUDIT_KEY_PERMISSIONS`. Kode health menjelaskan keadaan; `AUDIT_KEY_UNAVAILABLE` adalah kode penolakan tindakan.

## 8. UI/UX Specification

M3 mengaktifkan tiga modul yang sudah ada kerangkanya (Document Input, Documents, Review) dan menambah satu komponen header. Tidak ada modul baru di sidebar; Processing, Reports, dan sebagian Settings tetap seperti M2.

### 8.1 Halaman dan modul

| Modul (route) | Isi M3 | Endpoint |
| --- | --- | --- |
| Header (semua halaman) | Pemilih profil aktif: nama profil atau tombol "Pilih profil"; menu ganti profil, buat profil | `/reviewer-profiles` |
| Document Input (`/input`) | Daftar pengajuan, form pengajuan, detail pengajuan dengan tab Sumber, Scan, Berkas, Dokumen, Relasi | `/submissions`, `/sources`, `/scans` |
| Documents (`/documents`) | Daftar dokumen lintas pengajuan dengan filter; detail dokumen | `/documents` |
| Review (`/review`) | Tab "Penugasan segmen": antrean penugasan `proposed` dan peringatan per pengajuan; detail berkas klaim; gabung episode | `/claims`, `/decisions` |
| Settings (`/settings`) | Bagian Profil petugas (daftar, nonaktifkan) dan status kunci audit (versi aktif, status, petunjuk cadangan) | `/reviewer-profiles`, `/health` |

### 8.2 Form pembuatan pengajuan

| Field | Kontrol | Validasi klien | Catatan |
| --- | --- | --- | --- |
| Faskes | Combobox dari `/facilities` + "Tambah faskes" (dialog kode + nama) | Wajib |  |
| Periode | Input bulan `YYYY-MM` | Wajib, format valid | Default bulan lalu |
| Jenis klaim | Radio RI / RJ | Wajib, tanpa default | Teks bantu: "RI dan RJ pada periode yang sama adalah dua pengajuan terpisah" |
| Jenis pengajuan | Select Awal / Susulan / Koreksi / Kirim ulang | Wajib, default Awal |  |
| Pengajuan induk | Multi-select pengajuan faskes yang sama | Wajib bila bukan Awal | Pengajuan `closed` boleh dipilih dan ditandai |
| Catatan | Textarea | Maks 500 karakter | Peringatan: jangan menulis identitas pasien |

Sebelum simpan, UI menampilkan peringatan (bukan blokir) bila sudah ada pengajuan tidak `closed` dengan faskes, periode, dan jenis klaim yang sama. Selama permintaan, tombol Simpan nonaktif dan form terkunci. Perilaku timeout dan status tidak pasti: §7.4. Setelah simpan, UI membuka detail pengajuan pada tab Sumber.

### 8.3 Pemilihan folder lokal

- Alur utama: field teks path absolut + tombol "Daftarkan folder". Validasi dilakukan server; error ditampilkan dari `reason` (`Folder tidak ditemukan`, `Bukan folder`, `Tidak dapat dibaca`, `Path harus absolut`).
- Browser tidak dapat memberi path absolut dari dialog pilih folder, dan `GET /fs/browse` tidak dibuat di M3 (OQ-05), sehingga M3 memakai field teks saja. Teks bantu menjelaskan cara menyalin path dari File Explorer.
- Setelah terdaftar, UI hanya menampilkan `label` (default: nama folder terakhir) dan tidak menampilkan path lagi, sesuai ARCHITECTURE §6.2.
- Pratinjau drag-and-drop M2 tetap sebagai fitur sekunder yang tidak mengunggah file.

### 8.4 Hasil scan

- Tombol "Scan" per sumber dan kotak centang "Hitung ulang semua hash". Saat `queued`/`running`: indikator kemajuan (`files_seen`), tombol Scan nonaktif, tombol "Batalkan", polling 1 detik. Saat `cancel_requested`: teks "Menghentikan scan…".
- Status akhir ditampilkan dengan label: Selesai, Selesai dengan galat, Gagal, Dibatalkan, Terputus. Scan `cancelled`, `failed`, atau `interrupted` menampilkan catatan bahwa file yang sudah terdaftar tetap tersimpan dan lokasi hilang belum diperiksa.
- Ringkasan selesai berupa baris stat tile: Ditemukan, Dokumen baru, Dipakai ulang, Lokasi baru, Berubah, Hilang, Gagal dibaca, Dilewati.
- Tabel riwayat scan: waktu, status, durasi, hitungan. Scan `interrupted` atau `failed` menampilkan tombol "Ulangi".
- Peringatan agregat: "12 file tanpa dugaan SEP", "3 file dengan lebih dari satu dugaan SEP", "2 dokumen dengan dugaan berbeda antar-lokasi", "5 file dugaan jenis layanan berbeda dengan pengajuan". Setiap peringatan membuka daftar yang tersaring.

### 8.5 Dokumen dan lokasi

- Daftar: nama file (lokasi pertama yang hadir) + jumlah lokasi lain, jumlah halaman, ukuran, status baca, status penugasan, ikon peringatan. Pencarian nama file berjalan di server (`q`).
- Detail dokumen: blok Konten (`document_id`, SHA-256 dipendekkan + salin, ukuran, halaman, status baca + kode alasan); tabel Lokasi (pengajuan, sumber, path relatif, nama file, hadir/hilang, pertama/terakhir terlihat, dugaan dengan label `origin` "dari nama file"/"dari folder"); blok Segmen (halaman 1–N, "segmen dugaan satu file") dengan penugasan aktif dan riwayat; tombol "Buka PDF" (nonaktif bila tidak ada lokasi hadir).
- Dugaan selalu tampil dengan gaya "dugaan" (teks miring + lencana origin), tidak pernah sebagai fakta.

### 8.6 Episode dan berkas klaim

- Tab Berkas pada pengajuan: tabel berkas dengan nomor SEP + lencana status (`Tanpa SEP`, `Dugaan`, `Dikonfirmasi`), jumlah segmen per status penugasan, status akhir "Belum dikonfirmasi".
- Detail berkas: episode (nomor SEP, status, asal), daftar segmen yang ditugaskan dengan dokumen dan halaman, riwayat penugasan dan keputusan, tautan episode (digabung ke/dari).
- Saran gabung: berkas lain di pengajuan yang sama dengan dugaan SEP identik ditampilkan sebagai "Kemungkinan episode sama", bukan digabung otomatis.

### 8.7 Konfirmasi atau koreksi penugasan

- Setiap penugasan aktif di pengajuan yang sedang dibuka memiliki aksi: Konfirmasi (untuk `proposed`), Pindahkan ke berkas lain (combobox berkas **di pengajuan yang sama**), Lepaskan. Alasan opsional untuk semua aksi (OQ-18). Penugasan segmen yang sama di pengajuan lain ditampilkan hanya sebagai informasi ("Juga terdaftar di pengajuan …").
- Gabung episode: dialog dua kolom (asal → tujuan) dengan ringkasan segmen yang akan dipindahkan, dan teks "Episode asal tidak dihapus". Riwayat berkas menampilkan tombol "Batalkan penggabungan" yang membuat keputusan baru (OQ-21).
- Tanpa profil aktif: tombol aksi nonaktif dengan teks "Pilih profil petugas untuk membuat keputusan". Kunci audit tidak tersedia: banner merah di Review dan aksi nonaktif.
- Konflik `STALE_BASIS`: notice "Data berubah sejak dibuka" + muat ulang otomatis baris itu.
- Tidak ada kata disetujui, layak, atau bayar di label mana pun (invarian 2).

### 8.8 Status pengajuan

- Lencana status di daftar dan header detail: Terbuka, Dalam pemeriksaan, Ditutup (`draft` tidak dipakai di M3). Perubahan Terbuka → Dalam pemeriksaan terjadi otomatis pada keputusan pertama dan diberi keterangan di riwayat.
- Tombol "Tutup pengajuan" membuka dialog konfirmasi yang menjelaskan konsekuensi (tidak dapat dibuka kembali; koreksi lewat pengajuan baru) dan menampilkan hitungan penugasan yang masih `proposed`.
- Pengajuan `closed`: banner "Pengajuan ditutup pada … oleh …", semua tombol ubah disembunyikan, tombol "Buat pengajuan koreksi/susulan" yang mengisi induk otomatis.

## 9. Security & Privacy

| Kanal | Kontrol M3 | Cara verifikasi |
| --- | --- | --- |
| Log aplikasi | Pesan log hanya memuat ID dan hitungan. Filter logging memotong traceback ke nama kelas exception untuk modul `scan` dan `documents`; pesan exception dari OS (yang memuat path) tidak dicatat | Test menjalankan scan dengan nama file sintetis berisi penanda unik lalu memeriksa `dprs.log` |
| Log akses | Bila D-2 diperbaiki: middleware mencatat method, templat route (`/api/v1/documents/{document_id}`), status, durasi; tanpa query string dan body | Test dengan `?q=<penanda>` |
| `audit_events` | Hanya kolom §2.12. `action` berupa kode tetap (`submission.created`, `source.registered`, `scan.completed`, `assignment.decided`, …) | Test memindai semua kolom teks audit untuk penanda |
| Pesan error | `detail` dari templat tetap; tidak ada `str(exc)` dari OS atau DuckDB yang diteruskan | Test untuk setiap kode error M3 |
| Respons API | Path absolut sumber tidak pernah dikembalikan; `Content-Disposition` memakai `document_id.pdf` | Test respons `GET /submissions/{id}`, `/sources` |
| Penyajian PDF | Path dibentuk dengan `resolve_within(source_root, relative_path)`; symlink/junction yang keluar dari sumber ditolak; ukuran dan SHA-256 seluruh file diverifikasi dari handle yang sama **sebelum byte pertama dan untuk setiap respons**; tanpa cache; di Windows file dibuka tanpa `FILE_SHARE_WRITE` selama pengiriman; risiko residual di Linux dicatat (DOC_STD §1.3e) | Test traversal `..`, symlink, isi berubah dengan ukuran dan `mtime` sama, Range, file sedang dibuka untuk ditulis (Windows acceptance) |
| Scan | Tidak mengikuti symlink/junction direktori; membuka file read-only; tidak menulis ke sumber | Test fixture symlink (Linux) dan junction (Windows acceptance) |
| PDF berbahaya | Pemeriksaan ukuran (≤ 500 MB) dan header `%PDF-` sebelum pustaka PDF; `PdfInspector` hanya membaca jumlah halaman; soft timeout di thread (hasil terlambat dibuang dan tidak pernah ditulis); kapasitas thread tertinggal yang aktif dibatasi dan slot dilepas saat thread selesai; hard timeout lewat proses terpisah dengan penghentian dan pembersihan proses anak bila mode `process` dipilih (ARCHITECTURE §4.2) | Fixture PDF rusak, terenkripsi, besar, dan inspector tiruan yang menggantung lalu selesai |
| Kunci HMAC | 32 byte CSPRNG, file atomik, `0600`/folder `0700` di Linux; ACL user saja di Windows; tidak di DB, `.env`, log, snapshot, backup; sidik di `audit_key_versions` | Test unit + Windows acceptance untuk ACL |
| Profil | Atribusi, bukan autentikasi; DPRS tetap bind loopback | Test konfigurasi M1 yang sudah ada |
| Data sintetis | Semua fixture memakai nomor SEP fiktif dan PDF buatan test | Review PR |

HMAC di M3 belum menghitung nilai field apa pun karena belum ada perubahan nilai identitas. Kunci tetap dibuat dan diverifikasi agar kontrak audit siap dan aturan "tindakan ditolak bila kunci tidak tersedia" sudah teruji sebelum M7.

## 10. Edge Cases and Risk Register

### 10.1 Edge cases

| # | Kasus | Perilaku yang dirancang | Status |
| --- | --- | --- | --- |
| E-01 | PDF identik dengan nama berbeda | Satu `document_id`; dua `document_locations` dengan `file_name` masing-masing; dugaan per lokasi; peringatan bila dugaan SEP berbeda | Sesuai §2.7 |
| E-02 | PDF identik di dua folder (sumber sama atau beda) | Satu dokumen, dua lokasi; satu segmen; dua dugaan menghasilkan dua episode `hint` bila keduanya punya dugaan SEP | Sesuai §2.9; dampak UX di OQ-11 |
| E-03 | File berubah di path yang sama | Size/mtime berubah → hash ulang → konten baru: baris lokasi baru dengan `replaces_location_id`, baris lama `is_present=false` dan tetap menunjuk dokumen lama; dokumen lama, segmen, dan penugasannya tetap | Diputuskan (OQ-09) |
| E-04 | File dipindah | Lokasi lama `is_present=false`; lokasi baru menunjuk `document_id` yang sama; tidak ada segmen atau penugasan baru | Sesuai §1.3d |
| E-05 | File dihapus | Lokasi `is_present=false`; dokumen, segmen, penugasan tetap; `GET /file` → 410 bila tidak ada lokasi lain | Sesuai |
| E-06 | File rusak/terenkripsi/bukan PDF walau berekstensi `.pdf` | Terdaftar dengan sha256 dan ukuran, `page_count=null`, `read_status=pending`, `read_error_code` (`pdf_corrupt`, `pdf_encrypted`, `pdf_timeout`, `not_pdf`), tanpa halaman dan segmen | Diputuskan (OQ-10) |
| E-07 | File tidak dapat dibuka (terkunci aplikasi lain, izin) | Tidak didaftarkan; `files_skipped` naik; scan `completed_with_errors`; dicoba lagi di scan berikutnya | – |
| E-08 | Folder tanpa PDF | Scan `completed` dengan semua hitungan 0; UI "Tidak ada file PDF di folder ini" | – |
| E-09 | Subfolder bertingkat | Ditelusuri penuh; `relative_path` memakai `/`; dugaan folder diambil dari segmen path sesuai pola versi `run` | – |
| E-10 | Path sangat panjang (> 260 karakter Windows) | Dicoba dengan awalan `\\?\`; bila gagal, `files_skipped` | Windows acceptance |
| E-11 | Nama file dengan karakter Unicode/spasi | Disimpan apa adanya (normalisasi NFC untuk perbandingan) | – |
| E-12 | Satu PDF dengan dugaan lebih dari satu SEP | Tidak dipilih otomatis: penugasan `unassigned` + peringatan `multiple_sep_hints`; petugas menugaskan manual | Diputuskan (OQ-12) |
| E-13 | Satu SEP di beberapa PDF | Setiap PDF memberi episode `hint` sendiri; UI menyarankan gabung; petugas `merge` | Sesuai §2.9 |
| E-14 | Nomor SEP tidak dikenali | Tidak ada dugaan SEP; penugasan `unassigned` dengan `run_id`; peringatan `no_sep_hint` | Diputuskan (OQ-08); pola menunggu OQ-19 |
| E-15 | Dua pengajuan scan konten yang sama | Dokumen dipakai ulang; lokasi baru per sumber; segmen sama; rantai penugasan terpisah per pengajuan; penugasan pengajuan lama tidak berubah | Diputuskan (ADR-50) |
| E-16 | Dua scan bersamaan atas konten yang sama | Get-or-create di writer (satu thread) membaca ulang `sha256`; UNIQUE menjamin satu ID | Sesuai §1.3a |
| E-17 | Pengajuan sudah `closed` | Semua tulis ditolak `409 SUBMISSION_CLOSED` di writer; scan berjalan berhenti; baca tetap | Sesuai §2.8 |
| E-18 | Profil petugas belum dipilih atau nonaktif | Keputusan dan penutupan ditolak `409 PROFILE_REQUIRED`/`PROFILE_INACTIVE`; scan dan registrasi tetap boleh (aktor `system`) | Diputuskan (OQ-04) |
| E-19 | Kunci HMAC tidak tersedia/tidak cocok | Health `degraded`; keputusan dan penutupan `503 AUDIT_KEY_UNAVAILABLE`; scan tetap berjalan (audit event sistem tanpa HMAC) | Sesuai §6.1; OQ-13 |
| E-20 | Folder sumber dihapus/drive dilepas | Scan `failed` `SOURCE_UNAVAILABLE`; lokasi **tidak** ditandai hilang (agar drive yang dilepas tidak membuat semua lokasi `is_present=false`) | – |
| E-21 | Backend mati di tengah scan | Batch yang dikomit tetap; scan `interrupted` saat startup; scan ulang idempoten | – |
| E-22 | File berubah antara hash dan registrasi | mtime dicek ulang setelah hash; bila berubah, file dilewati untuk scan berikutnya | – |
| E-23 | Sumber yang sama didaftarkan di dua pengajuan | Diizinkan; lokasi per `source_id`, dokumen dipakai ulang | – |
| E-24 | Sumber bersarang (folder A dan subfolder A/B di pengajuan sama) | Ditolak 422 `SOURCE_PATH_INVALID` reason `overlaps_existing`; path yang sama di pengajuan sama mengembalikan sumber yang ada; path yang sama di pengajuan lain diperbolehkan | Diputuskan (review PR #4) |
| E-25 | Scan dibatalkan di tengah | Batch berjalan selesai atomik; `cancelled`; batch terkomit tetap; lokasi hilang tidak ditandai; scan berikutnya melengkapi | Diputuskan (DATABASE §2.13) |
| E-26 | `pypdf` menggantung | Soft timeout: file `pdf_timeout`, scan lanjut, hasil terlambat dibuang. Selama slot thread tertinggal yang aktif penuh, file berikutnya `pdf_not_inspected` (bukan rusak); slot dilepas saat thread selesai dan pemeriksaan berjalan lagi; scan `completed_with_errors` (`PDF_INSPECTOR_SATURATED`). Mode `process`: proses dihentikan paksa dan dibersihkan | Diputuskan (OQ-03) |
| E-27 | File disajikan setelah diubah tanpa scan ulang | Verifikasi SHA-256 gagal → lokasi hadir lain dicoba → `409 SOURCE_CHANGED`; tidak ada byte konten berbeda yang dikirim | Diputuskan (DOC_STD §1.3e) |

### 10.2 Risk register

| # | Risiko | Dampak | Kemungkinan | Mitigasi |
| --- | --- | --- | --- | --- |
| R-01 | Scan ribuan file melebihi batas writer (60 detik) atau timeout UI (5 detik) | Tinggi | Tinggi | Worker scan lokal + batch + polling (OQ-01) |
| R-02 | Nama file atau path bocor lewat traceback/log | Tinggi | Sedang | Filter logging, test penanda (bagian 9) |
| R-03 | Perilaku DuckDB saat `UPDATE` kolom ber-index/FK | Sedang | Sedang | Kolom mutable tanpa index; spike test M3.2 |
| R-04 | Pustaka PDF macet atau memakan memori pada file berbahaya; soft timeout tidak menghentikan thread | Sedang | Sedang | Batas ukuran, cek header, soft timeout + batas thread tertinggal; mode `process` untuk hard timeout bila Windows acceptance menunjukkan perlu |
| R-05 | ACL Windows untuk kunci tidak dapat diterapkan tanpa Administrator | Sedang | Rendah | Asumsi di ARCH §6.1; diuji di Windows acceptance; fallback health `AUDIT_KEY_PERMISSIONS` |
| R-06 | Ledakan episode `hint` (satu SEP di banyak PDF) membebani petugas | Sedang | Tinggi | Saran gabung di UI (OQ-11); evaluasi ulang dengan data sintetis realistis |
| R-07 | Konflik model penugasan lintas pengajuan | Tinggi | Pasti terjadi pada pengiriman ulang | Diselesaikan ADR-50: `submission_id` wajib, aktif per pasangan |
| R-12 | Hash ulang seluruh file di setiap respons PDF memperlambat penampil, terutama untuk PDF besar atau klien yang memakai `Range` | Sedang | Sedang | UI memuat PDF dalam satu permintaan penuh; ukur di Windows acceptance; cache hanya lewat ADR baru bila perlu |
| R-13 | Isi file berubah selama pengiriman setelah hash cocok | Rendah | Rendah | Windows: handle tanpa `FILE_SHARE_WRITE`; Linux: risiko residual diterima |
| R-14 | Pengajuan ganda karena timeout | Rendah | Sedang | Perlindungan UI §7.4; duplikat terlihat dan dapat ditutup |
| R-08 | Kunci HMAC hilang setelah reinstall | Sedang | Sedang | CLI cadangan kunci; health menampilkan status; petunjuk di Settings |
| R-09 | Pola dugaan SEP salah (false positive) | Rendah | Sedang | Keyakinan rendah, `origin`, versi pola di `processing_runs.settings`; tidak pernah fakta |
| R-10 | Pengujian Linux tidak mewakili Windows (path panjang, junction, ACL, OneDrive) | Sedang | Tinggi | Windows acceptance M3 dengan langkah eksplisit; CI windows-latest |
| R-11 | Ruang lingkup M3 membengkak ke M5–M9 | Sedang | Sedang | Batas tegas bagian 3 dan 13; review per slice |

## 11. Test Strategy

| Lapisan | Alat | Cakupan M3 | Data |
| --- | --- | --- | --- |
| Unit backend | pytest | Parser dugaan nama file/folder (versi pola), normalisasi path, cursor pagination, aturan transisi status, aturan `kind` vs induk, sidik HMAC, perhitungan penugasan aktif | Nilai fiktif |
| Test statis | pytest | Tidak ada `UPDATE`/`DELETE` atas tabel append-only; tidak ada `DELETE` atas tabel M3; repository tulis hanya dipanggil dari fungsi writer; tidak ada `str(exc)` di `detail` | Kode sumber |
| Integrasi DB | pytest + DuckDB file sementara | Migrasi 0001→0002 (kosong, berisi data, idempoten, gagal→rollback); constraint dan CHECK; get-or-create paralel; spike `UPDATE` lokasi | DB sementara |
| Integrasi API | `TestClient` + folder sementara | Semua endpoint, kode error, pagination, idempotensi, pengajuan `closed`, status otomatis `in_review`, profil terpilih server-side, kunci hilang/tidak cocok, verifikasi integritas PDF, penugasan lintas pengajuan (ADR-50) | PDF sintetis dibuat test (1, 6, 0 halaman; rusak; terenkripsi; bukan PDF berekstensi `.pdf`) |
| Privasi | pytest | Nama file dan nomor SEP berisi penanda unik; setelah suite, penanda tidak ada di log, `audit_events`, body error, header `Content-Disposition` | Penanda acak per run |
| Scan | pytest | Rekursif, identik beda nama, identik dua folder, berubah (rantai lokasi), dipindah, dihapus, folder kosong, sumber hilang, scan terputus, pembatalan `queued`/`running`, antrean FIFO satu worker, mtime berubah saat hash, `PdfInspector` tiruan yang menggantung (soft timeout, batas thread tertinggal) dan mode `process` (hard timeout) | Fixture folder |
| Kinerja (opsional, tidak di CI) | script `scripts/m3_scan_bench.py` | 5.000 PDF kecil: scan pertama, scan ulang tanpa perubahan, `full_rehash` | Dibuat script |
| Unit frontend | Vitest | Validasi form pengajuan, label status, pemetaan kode error ke pesan, logika polling | – |
| E2E frontend | Playwright + API tiruan | Buat profil → pengajuan → sumber → scan → hasil; konfirmasi/pindah/lepas; gabung episode; tutup pengajuan; tampilan `closed`; `STALE_BASIS`; kunci tidak tersedia | Fixture JSON |
| Windows acceptance | Runbook manual (W-M3-1 dst.) | ACL kunci tanpa Admin, path panjang, junction, nama Unicode, drive dilepas, folder OneDrive, kinerja nyata | Data sintetis di laptop user |

CI tetap 6 job; test baru masuk job yang ada. Test kinerja tidak masuk CI karena waktu dan disk.

## 12. Acceptance Criteria

Setiap kriteria memiliki langkah dan hasil yang dapat diperiksa. "Penanda" = string unik acak yang disisipkan ke nama file atau nomor SEP sintetis. Kolom "v0.2" menandai kriteria yang **diubah** atau **baru** karena keputusan 2026-12-11.

| ID | Langkah | Hasil yang harus terlihat | FR/NFR | v0.2 |
| --- | --- | --- | --- | --- |
| AC-01 | Jalankan backend M3 pada salinan DB M1 | `schema_migrations` berisi versi 2; ada file `backups/dprs-*-before-0002.duckdb`; `instance_id` sama dengan sebelum migrasi; 19 tabel M3 ada, termasuk `processing_runs` dan `source_scans` | NFR-11 | Diubah |
| AC-02 | Start pertama tanpa folder `keys/` | Ada tepat satu `keys/audit-hmac-v1.key` berukuran 32 byte; `audit_key_versions` berisi versi 1 `active` dengan sidik; kunci tidak ada di DB, log, atau snapshot | FR-38 | Tetap |
| AC-03 | Hapus file kunci, restart, lalu `POST /decisions`, `POST /submissions/{id}/close`, dan scan | Health `degraded` + `AUDIT_KEY_MISSING`; keputusan dan penutupan 503 `AUDIT_KEY_UNAVAILABLE` tanpa baris baru; scan tetap `completed` dengan audit event sistem tanpa HMAC; tidak ada kunci baru dibuat | FR-38 | Diubah |
| AC-04 | `POST /submissions` dengan `claim_type` kosong | 422 `VALIDATION_ERROR` dengan `loc` = `claim_type`; tidak ada baris baru | FR-02 | Tetap |
| AC-05 | Buat pengajuan `supplement` tanpa induk | 422 `INVALID_SUBMISSION_LINK` | FR-03 | Tetap |
| AC-06 | Buat pengajuan `correction` dengan induk `closed` | 201, status `open`; `submission_links` berisi 1 baris `corrects`; pengajuan induk tidak berubah (semua kolom sama) | FR-03, FR-05, FR-07 | Diubah |
| AC-07 | Daftarkan folder lewat path teks; baca `GET /submissions/{id}` dan `/sources`; panggil `GET /fs/browse` | Respons tidak memuat path absolut; audit `source.registered` tidak memuat path; `/fs/browse` 404 | FR-10 | Diubah |
| AC-08 | Scan folder berisi 3 subfolder bertingkat, 10 PDF, 2 file non-PDF, 1 file tersembunyi, 1 symlink/junction ke folder lain | `files_seen=10`; 10 lokasi; file non-PDF dan tersembunyi tidak terdaftar; isi folder tujuan symlink tidak ditelusuri; `relative_path` memakai `/` | FR-11, FR-13 | Diubah |
| AC-09 | Scan folder berisi file A dan salinan A dengan nama lain | 1 baris `documents`, 2 baris `document_locations` dengan `file_name` berbeda, 1 segmen | FR-12, E-01 | Tetap |
| AC-10 | Konten yang sama di sumber pengajuan kedua | `documents_reused=1`; `document_id` sama; lokasi baru di sumber kedua; tidak ada segmen baru; penugasan baru dengan `submission_id` pengajuan kedua; rantai penugasan pengajuan pertama tidak berubah (baris dan penugasan aktifnya sama) | E-15, ADR-50 | Diubah |
| AC-11 | Dua scan diminta bersamaan atas dua folder berisi konten sama | Keduanya selesai berurutan (satu `running` pada satu waktu); `SELECT sha256, count(DISTINCT document_id)` = 1 untuk setiap hash | NFR-03, FR-11 | Diubah |
| AC-12 | Scan ulang tanpa perubahan | Tidak ada hash ulang (dibuktikan lewat counter test); `last_seen_at` diperbarui; tidak ada baris baru di tabel mana pun selain `processing_runs`, `source_scans`, dan audit | FR-14 | Diubah |
| AC-13 | Ubah isi file di path yang sama, scan ulang | Dokumen baru dengan `sha256` baru; baris lokasi baru dengan `replaces_location_id` = lokasi lama; lokasi lama `is_present=false` dan `document_id`-nya tidak berubah; dokumen lama tetap beserta segmen dan penugasannya; tepat satu lokasi terkini untuk path itu | FR-14, E-03 | Diubah |
| AC-14 | Hapus file, scan ulang sampai selesai | Lokasi `is_present=false`; dokumen tetap; `GET /documents/{id}/file` → 410 `SOURCE_MISSING` | E-05 | Diubah |
| AC-15 | Folder sumber dilepas di tengah scan | Scan `failed` `SOURCE_UNAVAILABLE`; tidak ada lokasi yang berubah menjadi `is_present=false` | E-20, FR-14 | Diubah |
| AC-16 | PDF 6 halaman | `page_count=6`; 6 baris `pages`; 1 segmen halaman 1–6 `m3_whole_file`, `doc_type=null`, `run_id` merujuk `processing_runs` | FR-15–17 | Diubah |
| AC-17 | PDF rusak, PDF terenkripsi, dan file `.pdf` tanpa header `%PDF-` | Ketiganya terdaftar dengan `read_status=pending` dan `read_error_code` (`pdf_corrupt`, `pdf_encrypted`, `not_pdf`), tanpa `pages` dan segmen; scan `completed_with_errors`; file lain tetap terdaftar | E-06, FR-15 | Diubah |
| AC-18 | Folder tanpa PDF | Scan `completed`, semua hitungan 0; UI menampilkan teks kosong | E-08 | Tetap |
| AC-19 | Nama file berisi satu dugaan SEP (pola dari contoh OQ-19) | Lokasi `hints.sep_number.origin=file_name`; 1 episode `hint`; 1 berkas; 1 penugasan `proposed`, `origin=file_name`, `submission_id` terisi, `run_id` terisi, `decision_id` null | FR-20, FR-22, FR-24 | Diubah |
| AC-20 | Dua file berbeda dengan dugaan SEP sama | 2 episode `hint` terpisah, 2 berkas; UI menampilkan saran gabung; tidak ada `episode_links` | FR-22, E-13 | Tetap |
| AC-21 | Nama file dengan dua dugaan SEP; nama file tanpa dugaan SEP | Keduanya mendapat penugasan `unassigned` dengan `submission_id` dan `run_id`, `claim_id` null; peringatan `multiple_sep_hints` / `no_sep_hint`; tidak ada episode yang dibuat dari file dua dugaan | FR-24, FR-25, E-12, E-14 | Diubah |
| AC-22 | Folder `RJ` pada pengajuan `RI` | Peringatan jenis layanan; `claim_type` pengajuan tetap `RI` | FR-21 | Tetap |
| AC-23 | `POST /decisions` tanpa profil terpilih; dengan `profile_id` berbeda dari profil terpilih; dengan profil nonaktif | 409 `PROFILE_REQUIRED`, `PROFILE_REQUIRED`, `PROFILE_INACTIVE`; 0 baris baru di `review_decisions`, `segment_assignments`, `audit_events` | FR-32 | Diubah |
| AC-24 | Konfirmasi penugasan `proposed` pada pengajuan `open` | 1 keputusan `confirm`, ≥ 1 `decision_basis`, 1 penugasan baru `confirmed` dengan `submission_id` sama dan `replaces_assignment_id` = penugasan lama, 1 audit event dengan `decision_id` sama; pengajuan menjadi `in_review` di transaksi yang sama (audit status sebelum/sesudah); baris penugasan lama byte-per-byte sama | FR-05, FR-33 | Diubah |
| AC-25 | Ulangi request AC-24 | 409 `STALE_BASIS` dengan `current_assignment_id`; tidak ada baris baru | 7.4 | Tetap |
| AC-26 | Pindahkan segmen ke berkas lain di pengajuan yang sama, lalu lepas | 2 keputusan `assign`; rantai 3 penugasan terhubung `replaces_assignment_id`, semuanya dengan `submission_id` sama; penugasan aktif `unassigned`, `claim_id` null | FR-34 | Diubah |
| AC-27 | Gabung episode X ke Y | 1 keputusan `merge`; 1 `episode_links merged_into` dengan `decision_id`; segmen aktif berkas X di pengajuan ini pindah ke berkas Y lewat penugasan baru; episode dan berkas X masih ada | FR-35 | Tetap |
| AC-28 | Tutup pengajuan dengan profil terpilih yang aktif | `status=closed`, `closed_at` dan `closed_by_profile_id` terisi; audit `submission.closed` dengan status sebelum/sesudah | FR-06 | Tetap |
| AC-29 | Setelah ditutup: daftarkan sumber, minta scan, keputusan, tutup lagi | Semuanya 409 `SUBMISSION_CLOSED`; jumlah baris semua tabel M3 tidak berubah; `GET` tetap 200 | FR-07, E-17 | Diubah |
| AC-30 | Tutup pengajuan saat scan berjalan | Scan berhenti `failed` `SUBMISSION_CLOSED`; batch yang dikomit sebelum penutupan tetap; tidak ada baris dengan waktu setelah `closed_at` | E-17 | Tetap |
| AC-31 | Jalankan suite privasi | 0 kemunculan penanda di `logs/dprs.log`, semua kolom `audit_events`, `source_scans`, semua body error, dan header respons | NFR-09 | Diubah |
| AC-32 | Test statis append-only | Gagal bila ditambahkan `UPDATE segment_assignments`, `UPDATE document_locations SET document_id`, atau `DELETE` atas tabel M3 (dibuktikan dengan test negatif) | 6.2 | Diubah |
| AC-33 | `GET /documents/{id}/file` dua kali dengan `Range: bytes=0-99` | Setiap respons 206, 100 byte, `Content-Disposition` berisi `<document_id>.pdf`; SHA-256 dihitung pada **setiap** permintaan (dibuktikan dengan counter test); tidak ada cache | FR-43 | Diubah |
| AC-34 | Ubah isi file tanpa scan ulang dengan ukuran sama dan `mtime` dipulihkan ke nilai semula, lalu `GET /documents/{id}/file` (penuh dan `Range`) | 409 `SOURCE_CHANGED` karena SHA-256 berbeda; 0 byte isi file dikirim (status dan header dikirim hanya setelah hash); tidak ada baris DB yang berubah | FR-43, E-27 | Diubah |
| AC-35 | Scan 5.000 PDF di laptop Windows user (Windows acceptance) | UI tetap merespons; scan ulang tanpa perubahan < 60 detik (NFR-04) | NFR-04, NFR-05 | Diubah |
| AC-36 | ACL kunci di Windows tanpa Administrator | `icacls` atas file kunci hanya menampilkan akun user; health tidak `AUDIT_KEY_PERMISSIONS` | NFR-10 | Tetap |
| AC-37 | Bandingkan folder sumber sebelum dan sesudah scan dan penyajian PDF | Daftar file, ukuran, dan mtime identik | NFR-08 | Tetap |
| AC-38 | CI pada setiap slice | 6/6 hijau; `docs/openapi.json` sama dengan yang dihasilkan | NFR-12 | Tetap |
| AC-39 | Penugasan lintas pengajuan: konfirmasi segmen S di pengajuan P2 setelah P1 `closed` | Penugasan aktif S di P1 tetap baris yang sama; P2 mendapat baris baru; query penugasan aktif mengembalikan tepat satu baris per (S, P1) dan (S, P2) | ADR-50 | Baru |
| AC-40 | `assign` ke `claim_id` milik pengajuan lain | 422 `DECISION_INVALID`; 0 baris baru | ADR-50, FR-34 | Baru |
| AC-41 | Dua keputusan bersamaan atas penugasan aktif yang sama | Tepat satu sukses; yang lain 409 `STALE_BASIS`; UNIQUE(`replaces_assignment_id`) tidak pernah dilanggar | §6.2 | Baru |
| AC-42 | Batalkan scan `queued` | Status langsung `cancelled`; tidak ada file yang dibaca | FR-19 | Baru |
| AC-43 | Batalkan scan `running` setelah ≥ 1 batch dikomit | `cancel_requested` lalu `cancelled`; batch terkomit tetap; tidak ada lokasi yang ditandai hilang; scan berikutnya melengkapi tanpa duplikat | FR-19, E-25 | Baru |
| AC-44 | Batalkan scan berstatus `completed`; batalkan `cancelled` dua kali | 409 `SCAN_NOT_CANCELLABLE`; 200 dengan status `cancelled` | FR-19 | Baru |
| AC-45 | Hentikan backend saat scan `running` dan satu scan `queued`, lalu start | Keduanya `interrupted`; tidak ada scan yang berjalan otomatis | FR-19 | Baru |
| AC-46 | `PdfInspector` tiruan menggantung pada satu file lalu selesai setelah batas waktu (mode `thread`) | File itu `pdf_timeout`; scan lanjut; hasil yang datang belakangan tidak ditulis ke DB (dibuktikan dengan nilai sentinel); slot dilepas setelah thread selesai | FR-15, E-26 | Baru |
| AC-47 | Inspector tiruan menggantung pada 3 file berturut-turut (kapasitas 2), lalu thread pertama selesai | File ke-3 `pdf_not_inspected` (bukan `pdf_corrupt`) dan tetap terdaftar; setelah slot dilepas, file berikutnya diperiksa normal; scan `completed_with_errors`, `error_code=PDF_INSPECTOR_SATURATED` | FR-15, E-26 | Baru |
| AC-48 | Mode `process` dengan inspector tiruan menggantung; lalu scan selesai dan backend berhenti | Proses pembantu dihentikan (`terminate`, lalu `kill` bila perlu) setelah batas waktu; file `pdf_timeout`; proses pembantu baru dipakai untuk file berikutnya; `multiprocessing.active_children()` kosong setelah scan dan setelah shutdown | FR-15 | Baru |
| AC-49 | Ubah nama profil | 200; audit `profile.renamed` dengan `field_key=display_name` tanpa nama lama/baru; keputusan lama tetap menyimpan `profile_name_at_decision` lama | FR-30 | Baru |
| AC-50 | Pilih profil, restart backend, baca `GET /reviewer-profiles` | `current_profile_id` sama (tersimpan di `settings`) | FR-30 | Baru |
| AC-51 | Batalkan penggabungan episode | Keputusan `merge` baru dengan `supersedes`; `episode_links merge_reverted`; penugasan baru mengembalikan segmen ke berkas asal; keputusan dan tautan lama tidak berubah | FR-35 | Baru |
| AC-52 | File berubah di satu lokasi, lokasi hadir lain masih utuh | `GET /documents/{id}/file` mengirim dari lokasi yang utuh (200) | FR-43 | Baru |
| AC-53 | Coba buat penugasan awal kedua untuk pasangan (`segment_id`, `submission_id`) yang sudah punya penugasan aktif `proposed`, `confirmed`, dan `unassigned` (lewat scan ulang dan lewat repository langsung) | Ketiganya ditolak atau dilewati tanpa baris baru; pemeriksaan invarian: tepat satu penugasan aktif dan satu baris awal per pasangan | ADR-50, §6.2 | Baru |
| AC-54 | Penugasan pengganti yang merujuk baris yang sudah tergantikan, atau penugasan milik pasangan lain | 409 `STALE_BASIS` / 422 `DECISION_INVALID`; 0 baris baru | ADR-50, §6.2 | Baru |
| AC-55 | Dua pembuatan lokasi awal untuk path yang sama (satu batch, dua batch, dua scan) | Tepat satu baris awal dan satu lokasi terkini per path | FR-13, §6.2 | Baru |
| AC-56 | File hilang (scan lengkap), lalu muncul kembali dengan konten sama | Baris kepala rantai yang sama kembali `is_present=true`; tidak ada baris baru | FR-14 | Baru |
| AC-57 | File hilang, lalu muncul kembali dengan konten berbeda; kemudian kembali ke konten awal (A → B → A) | Setiap perubahan konten membuat baris pengganti yang merujuk kepala rantai terkini; rantai berisi 3 baris; tepat satu terkini | FR-14, E-03 | Baru |
| AC-58 | Setiap lokasi memiliki `run_id` | `run_id` tidak null dan merujuk `processing_runs` milik scan yang membuat baris; scan ulang tidak mengubah `run_id` baris lama | §6.1 | Baru |
| AC-59 | Daftarkan folder A lalu subfolder A/B (dan sebaliknya) di pengajuan yang sama; daftarkan A dua kali; daftarkan A di pengajuan lain | 422 `SOURCE_PATH_INVALID` `overlaps_existing` untuk bersarang; 200 dengan sumber yang sama untuk A dua kali; 201 di pengajuan lain | FR-10, E-24 | Baru |
| AC-60 | UI: permintaan `POST /submissions` timeout (API tiruan menahan respons), lalu respons sebenarnya berhasil di server | UI tidak mengirim ulang otomatis; menampilkan status tidak pasti; daftar dimuat ulang dan pengajuan baru disorot; "Tetap buat baru" membutuhkan klik eksplisit (Playwright) | §7.4 | Baru |
| AC-61 | Windows: buka file sumber untuk ditulis di aplikasi lain, lalu `GET /documents/{id}/file` | Lokasi itu dilewati; 409/410 sesuai lokasi lain; tidak ada byte terkirim dari file yang sedang ditulis (Windows acceptance) | FR-43 | Baru |

## 13. Implementation Slices M3.2–M3.7

M3.1 adalah spesifikasi ini beserta PR dokumentasi keputusannya. Setiap slice satu PR ke `main`, dengan test, dokumentasi yang terdampak, dan CI hijau sebelum slice berikutnya.

| Slice | Isi | Bergantung | Kompleksitas | Acceptance criteria utama |
| --- | --- | --- | --- | --- |
| M3.2 Fondasi skema dan audit | Migrasi `0002` (19 tabel); repository append-only + test statis; kelas error M3; `Storage.keys_dir`; pembuatan, verifikasi, dan sidik kunci HMAC; komponen health `audit_key`; CLI cadangan kunci; filter log + log akses templat path (D-2); spike DuckDB (UPDATE kolom tanpa index, UNIQUE dengan banyak NULL, FK komposit nullable) | PR dokumentasi ini di-merge | Sedang | AC-01, AC-02, AC-32, AC-36 (Windows) |
| M3.3 Profil, faskes, pengajuan | Endpoint profil (termasuk ubah nama, nonaktifkan, profil terpilih di `settings`), faskes, pengajuan, tautan, penutupan + audit; pemilih profil di header; daftar, form, dan detail pengajuan | M3.2 | Sedang | AC-03 (penutupan), AC-04–AC-06, AC-28, AC-49, AC-50, AC-60 |
| M3.4 Sumber dan scan | Registrasi sumber (path teks); `processing_runs` + `source_scans`; worker scan lokal dan antrean; penelusuran dengan batas OQ-20; SHA-256 streaming; `PdfInspector` (`pypdf`, soft timeout, batas thread tertinggal, mode `process`); registrasi batch dokumen, rantai lokasi, halaman, segmen; lokasi hilang; pembatalan; startup `interrupted`; UI scan + polling + batal | M3.3 | Besar | AC-07–AC-18, AC-29–AC-30, AC-42–AC-48, AC-55–AC-59 |
| M3.5 Dugaan, episode, berkas | Parser dugaan berversi (pola dari contoh OQ-19); episode `hint`, berkas, penugasan mesin `proposed`/`unassigned` per pengajuan; peringatan dan saran gabung; endpoint dokumen, segmen, berkas, PDF dengan verifikasi integritas dan Range; UI Documents dan tab Berkas | M3.4, contoh sintetis OQ-19 | Sedang | AC-10, AC-19–AC-22, AC-33, AC-34, AC-52, AC-53 (usulan mesin) |
| M3.6 Keputusan petugas | `POST`/`GET /decisions` (`confirm`, `assign`, `merge`, pembatalan merge), `decision_basis`, `STALE_BASIS`, status otomatis `in_review`, `episode_links`, `GET /audit-events`; UI Review | M3.5 | Besar | AC-03 (keputusan), AC-23–AC-27, AC-39–AC-41, AC-51, AC-53 (keputusan), AC-54 |
| M3.7 Pengerasan dan penerimaan | Suite privasi lengkap, benchmark 5.000 PDF, Windows acceptance runbook (ACL, junction, path panjang, Unicode, drive dilepas, mode `process` bila perlu), pembaruan PROJECT_STATUS | M3.6 | Kecil | AC-31, AC-35–AC-38, AC-61 |

## 14. Keputusan Open Questions (2026-12-11)

Semua open questions v0.1 sudah diputuskan user, kecuali OQ-19 yang menunggu contoh sintetis. Penerapan di dokumen acuan tercantum di kolom terakhir.

| ID | Keputusan | Diterapkan di |
| --- | --- | --- |
| OQ-01 | A: worker scan lokal (satu thread latar belakang dalam satu proses backend) + `source_scans` + polling | DATABASE §2.13, ARCHITECTURE §4 |
| OQ-02 | A: `processing_runs` dimajukan ke M3 | DATABASE §2.3, §2.4 |
| OQ-03 | `pypdf` di balik `PdfInspector`. Batas waktu di thread adalah **soft timeout** (thread tidak dapat dihentikan; hasil terlambat dibuang; batas thread tertinggal). **Hard timeout** hanya lewat isolasi proses (`DPRS_PDF_INSPECT_MODE=process`) bila diwajibkan | ARCHITECTURE §4.2 |
| OQ-04 | A: profil terpilih disimpan server-side di `settings` (`reviewer.current_profile_id`) | DATABASE §2.1, §2.3; API |
| OQ-05 | A: tidak ada `/fs/browse` di M3; path folder diketik | API; ARCHITECTURE §4 |
| OQ-06 | A: dibuat `open`, otomatis `in_review` pada keputusan pertama, `closed` terminal | DATABASE §2.14 |
| OQ-07 | Arah A dengan `submission_id` wajib di `segment_assignments` (juga untuk `unassigned`); penugasan aktif per `segment_id` + `submission_id`; `claim_id` selalu dari pengajuan yang sama | **ADR-50**; DATABASE §2.2, §2.3, §2.10; DOCUMENT_STANDARD §2 |
| OQ-08 | B: penugasan `unassigned` dari mesin untuk segmen tanpa dugaan SEP | DATABASE §2.10; DOCUMENT_STANDARD enum |
| OQ-09 | B: riwayat lokasi lewat baris baru + `replaces_location_id`; `documents.supersedes` dihapus dari rancangan | DATABASE §2.3, §2.7; DOCUMENT_STANDARD §1.2, §1.3c |
| OQ-10 | A: `read_status=pending` + `read_error_code` | DATABASE §2.3; ARCHITECTURE §4.2 |
| OQ-11 | A: saran gabung, tanpa penggabungan otomatis | DATABASE §2.9 (tetap) |
| OQ-12 | A: beberapa dugaan SEP → peringatan, `unassigned`, tidak dipilih otomatis | DATABASE §2.10; spesifikasi §5 |
| OQ-13 | A: kunci audit tidak tersedia menolak keputusan dan penutupan, tidak menghentikan scan | ARCHITECTURE §6.1; API |
| OQ-14 | `folder_name` termasuk `sep_origin` | DATABASE §2.3; DOCUMENT_STANDARD enum |
| OQ-15 | Dokumentasi mengikuti URN problem M1 (`urn:dprs:problem:<code-kebab>`) | API |
| OQ-16 | B: tanpa `Idempotency-Key` di M3; pengiriman ganda dicegah di UI | API; spesifikasi §7.4 |
| OQ-17 | Nama profil boleh diubah dengan audit; nama faskes tidak diubah di M3 | DATABASE §2.3; API |
| OQ-18 | Alasan pindah/lepas penugasan opsional | DATABASE §2.10 |
| OQ-19 | **Menunggu contoh sintetis** format nomor SEP dan konvensi nama folder dari user. Tidak ada pola yang dikarang; parser dugaan dibuat di M3.5 setelah contoh tersedia | PROJECT_STATUS |
| OQ-20 | Lewati file tersembunyi/sistem, maksimum 500 MB per file, tidak mengikuti symlink/junction | ARCHITECTURE §4 |
| OQ-21 | Pembatalan penggabungan = keputusan baru yang diaudit (`supersedes` + `merge_reverted`) | DATABASE §2.9 (tetap); API |
| OQ-22 | `meta.json` tidak dibuat di M3 | ARCHITECTURE §3.3, §5 |
| OQ-23 | Target awal NFR-04 disetujui, diverifikasi di Windows acceptance | Spesifikasi §4 |
| E-24 | Sumber bersarang dalam satu pengajuan ditolak (`SOURCE_PATH_INVALID`, `overlaps_existing`); sumber yang sama di pengajuan berbeda diperbolehkan (review PR #4) | API; spesifikasi FR-10, §10 |

Butir yang masih terbuka dan tidak menghalangi M3.2: OQ-19 (prasyarat M3.5), nilai awal batas waktu `PdfInspector` (30 detik) dan batas thread tertinggal (2) yang dapat disesuaikan setelah Windows acceptance.

## Urutan implementasi

Urutan teraman tetap M3.2 → M3.3 → M3.4 → M3.5 → M3.6 → M3.7. Skema dan kunci audit dikunci lebih dulu agar setiap slice berikutnya menulis audit dengan benar sejak awal; scan dibangun sebelum dugaan agar registrasi konten teruji tanpa logika SEP; keputusan petugas dibuat terakhir karena bergantung pada semua entitas sebelumnya.

| Slice | Kompleksitas | Risiko utama | Syarat mulai |
| --- | --- | --- | --- |
| M3.2 | Sedang | Perilaku UNIQUE/FK DuckDB pada rancangan rantai | PR dokumentasi keputusan di-merge |
| M3.3 | Sedang | Aturan status dan profil terpilih | M3.2 di-merge |
| M3.4 | Besar | Kinerja, file system Windows, PDF yang menggantung | M3.3 di-merge |
| M3.5 | Sedang | Pola dugaan salah | M3.4 di-merge, contoh OQ-19 tersedia |
| M3.6 | Besar | Konkurensi dan transaksi multi-tabel | M3.5 di-merge |
| M3.7 | Kecil | Perbedaan Linux vs Windows | Semua slice di-merge |

## Riwayat perubahan

| Tanggal | Versi | Perubahan |
| --- | --- | --- |
| 2026-12-11 | v0.2.2 | Review PR #5 tanpa mengubah keputusan: FK komposit `source_scans` → `sources`; `replaces_location_id`/`replaces_assignment_id` tanpa FK self-reference karena snapshot DuckDB 2.0.1 gagal (DATABASE §2.15 spike 4), invarian tetap ditegakkan writer |
| 2026-12-11 | v0.2.1 | Finalisasi saat implementasi M3.2 tanpa mengubah keputusan: `SCAN_NOT_CANCELLABLE` memakai field `scan_status`; nama kolom `audit_events.occurred_at`, `document_locations.mtime_ns`, `sources.root_path` (DATABASE §2.3); hasil spike DuckDB di DATABASE §2.15 (FK komposit penugasan dideklarasikan) |
| 2026-12-11 | v0.2 | Keputusan OQ-01…OQ-23 (kecuali OQ-19) dan ADR-50 diterapkan: penugasan per pengajuan, rantai lokasi per path, `processing_runs` dan `source_scans`, status dan pembatalan scan, siklus status pengajuan, `PdfInspector` soft/hard timeout, verifikasi integritas PDF; acceptance criteria diubah (AC-01, 03, 06–08, 10–17, 19, 21, 23, 24, 26, 29, 31–35) dan ditambah (AC-39–AC-61, termasuk revisi review PR #4: penegakan invarian rantai, kapasitas `PdfInspector`, verifikasi integritas tanpa cache, pengiriman ganda, E-24); spesifikasi masuk repo sebagai `docs/M3_SPECIFICATION.md` |
| 2026-12-10 | v0.1 | Analisis dan spesifikasi awal untuk review |
