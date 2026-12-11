# DPRS — API

Status: DRAF v0.5 (rencana endpoint disesuaikan dengan ADR-40…50 dan roadmap sementara; endpoint M3 difinalkan setelah keputusan Tahap 1 M3, 2026-12-11; kontrak rinci M3 di `M3_SPECIFICATION.md` §7). Spesifikasi lengkap dihasilkan otomatis oleh FastAPI (`/api/v1/openapi.json`) dan disalin ke `docs/openapi.json` setiap milestone.

## Konvensi
- Prefix berversi: **`/api/v1`**. Perubahan yang merusak kompatibilitas → `/api/v2`; v1 dipertahankan selama masa transisi.
- JSON, `snake_case`, ID berupa UUID string, waktu ISO 8601 dengan offset.
- Error memakai format **RFC 9457 `application/problem+json`**: `{ "type", "title", "status", "detail", "code" }`, dengan `code` stabil (mis. `NOT_FOUND`, `VALIDATION_ERROR`, `INTERNAL_ERROR`) dan `type` berupa URN `urn:dprs:problem:<code-kebab>`, yaitu `code` dalam huruf kecil dengan `_` diganti `-` (mis. `NOT_FOUND` → `urn:dprs:problem:not-found`), sebagaimana diterapkan sejak M1 (`app/core/errors.py`). Error 500 tidak pernah membocorkan detail internal.
- Daftar memakai `?limit=&cursor=` (default 50, maksimum 200; cursor opaque) dan respons `{ "items": [...], "next_cursor": null }`.
- Idempotensi M3: tanpa header `Idempotency-Key`. Pengiriman ganda pengajuan dicegah di UI (tombol nonaktif selama permintaan, batas waktu permintaan tulis yang lebih panjang, dan pemeriksaan pengajuan serupa sebelum mengirim ulang setelah timeout; `M3_SPECIFICATION.md` §7.4); operasi lain idempoten secara alami (kode faskes unik, sumber yang sama dikembalikan, scan aktif dikembalikan, keputusan dengan konkurensi optimistis `STALE_BASIS`).
- Frontend DPRS dan DESKON memakai **API yang sama**. Tidak ada API khusus UI yang diam-diam berbeda.
- **Istilah** (sama dengan DATABASE §2.2): `submissions` = **pengajuan klaim** (tabel `claim_submissions`). `claims` = **berkas klaim**, yaitu berkas satu episode SEP di dalam satu pengajuan (tabel `claims`); `claims` **bukan** pengajuan klaim. `documents` = konten PDF; nama file ada di `locations[]`.
- Kode error domain M3: `SUBMISSION_CLOSED` (409, pengajuan tertutup menolak perubahan, DATABASE §2.8), `PROFILE_REQUIRED` (409, tidak ada profil terpilih atau `profile_id` berbeda, ADR-46), `PROFILE_INACTIVE` (409), `STALE_BASIS` (409, dasar keputusan bukan keadaan terkini, DATABASE §2.10–§2.11), `AUDIT_KEY_UNAVAILABLE` (503, kunci HMAC hilang/tidak cocok; hanya keputusan dan penutupan, ARCHITECTURE §6.1), `FACILITY_CODE_EXISTS` (409), `INVALID_SUBMISSION_LINK` (422), `DECISION_INVALID` (422), `SOURCE_PATH_INVALID` (422), `SOURCE_UNAVAILABLE` (409), `SCAN_NOT_CANCELLABLE` (409), `SOURCE_MISSING` (410), `SOURCE_CHANGED` (409), `RANGE_NOT_SATISFIABLE` (416). Kode health untuk kunci audit: `AUDIT_KEY_MISSING`, `AUDIT_KEY_MISMATCH`, `AUDIT_KEY_PERMISSIONS`.
- Autentikasi: tidak ada saat bind ke `127.0.0.1`. Bila suatu saat dibuka ke jaringan untuk DESKON, wajib token (`Authorization: Bearer`), lihat INTEGRATION.md.

## Endpoint per milestone
| Milestone | Method & path | Fungsi |
|---|---|---|
| M1 ✅ | `GET /api/v1/health` | Status keseluruhan + komponen `database` (engine, versi DuckDB, versi skema, memory_limit, threads, writer_running), `tesseract` (versi, bahasa terpasang/kurang), dan sejak M3.2 `audit_key` (`status` `ok`/`degraded`, `code` `AUDIT_KEY_MISSING`/`AUDIT_KEY_MISMATCH`/`AUDIT_KEY_PERMISSIONS` atau null, `active_version`; tidak pernah isi kunci). `degraded` pada `audit_key` membuat status keseluruhan `degraded`. `200` untuk `ok`/`degraded`, `503` bila database/writer gagal |
| M1 ✅ | `GET /api/v1/system/info` | `service: "dprs"`, `version`, `api_version`, `document_schema: "dprs.document/1"`, `instance_id`, `capabilities: [...]` |
| M1 ✅ | `POST /api/v1/system/snapshots` | Snapshot konsisten database (`{"format": "duckdb"\|"parquet"}`) → `201` dengan `snapshot_id`, `location` relatif terhadap data dir, `files` |
| M3 | `GET\|POST /api/v1/reviewer-profiles` · `PATCH /api/v1/reviewer-profiles/{id}` · `POST …/{id}/activate` · `POST …/{id}/deactivate` | Profil petugas lokal (ADR-46). Profil terpilih disimpan server-side (`settings`); `GET` mengembalikan `current_profile_id`. Ubah nama diaudit. Keputusan ditolak tanpa profil terpilih yang aktif |
| M3 | `GET\|POST /api/v1/facilities` | Daftar dan buat faskes (`code` unik). Nama faskes tidak diubah di M3 |
| M3 | `GET\|POST /api/v1/submissions` · `GET /api/v1/submissions/{submission_id}` · `POST …/{submission_id}/close` | Pengajuan klaim (satu `claim_type`), `kind`, induk via `submission_links`. Dibuat `open`; menjadi `in_review` otomatis pada keputusan pertama; `close` terminal (perubahan berikutnya → `409 SUBMISSION_CLOSED`). Tidak ada endpoint ubah status manual |
| M3 | `POST\|GET /api/v1/submissions/{submission_id}/sources` | Daftarkan folder (path teks absolut, divalidasi server, tidak pernah dikembalikan API). Path yang sama dalam satu pengajuan mengembalikan sumber yang sudah ada (`200`); sumber bersarang (folder induk atau subfolder dari sumber yang ada) dalam satu pengajuan ditolak `422 SOURCE_PATH_INVALID` (`overlaps_existing`); path yang sama di pengajuan lain diperbolehkan. **Tidak ada `/fs/browse` di M3** (keputusan OQ-05) |
| M3 | `POST /api/v1/sources/{source_id}/scans` · `GET /api/v1/scans/{scan_id}` · `POST /api/v1/scans/{scan_id}/cancel` · `GET /api/v1/submissions/{submission_id}/scans` | Scan rekursif oleh worker lokal: `202` + `scan_id`, polling status dan hitungan, pembatalan (DATABASE §2.13) |
| M3 | `GET /api/v1/submissions/{submission_id}/claims` · `GET /api/v1/claims/{claim_id}` | **Berkas klaim** per pengajuan (satu episode SEP per berkas), segmen dan riwayat penugasannya di pengajuan itu, status turunan; `final_status` disertai `basis_run_id` dan, bila konfirmasi lama tidak lagi berlaku, `previous_decision_id` |
| M3 | `GET /api/v1/documents` · `GET /api/v1/documents/{document_id}` · `GET /api/v1/documents/{document_id}/segments` | Daftar file + filter (`submission_id`, `source_id`, `read_status`, `is_present`, `q` atas nama file di lokasi); metadata DOCUMENT_STANDARD §2 dengan `locations[]` (termasuk riwayat per path) dan penugasan per pengajuan |
| M3 | `GET /api/v1/documents/{document_id}/file` | Stream PDF sumber (dukung HTTP Range) **setelah verifikasi integritas pada setiap respons**: ukuran dan SHA-256 file pada handle yang dipakai untuk mengirim harus sama dengan `documents`; tidak ada cache verifikasi dan tidak ada byte yang dikirim sebelum verifikasi selesai (DOCUMENT_STANDARD §1.3e). `409 SOURCE_CHANGED` bila berubah, `410 SOURCE_MISSING` bila tidak ada lokasi yang hadir |
| M3 | `POST /api/v1/decisions` · `GET /api/v1/decisions?target_type=&target_id=` | Keputusan petugas append-only (ADR-44): wajib profil terpilih yang aktif dan kunci audit tersedia, `target`, `action`, `submission_id`, dan `basis`. M3: `confirm`/`assign` atas penugasan segmen (berkas tujuan harus di pengajuan yang sama, ADR-50; alasan opsional), `merge` episode dan pembatalannya (keputusan `merge` baru dengan `supersedes`). Setiap keputusan menulis audit event dengan `decision_id` yang sama |
| M3 | `GET /api/v1/audit-events?entity_type=&entity_id=&submission_id=` | Audit trail (tanpa nilai identitas dan nama file; HMAC + `hmac_key_version`, ADR-45) |
| M4 | `POST /api/v1/submissions/{submission_id}/recaps` · `GET /api/v1/recaps/{import_id}` | Impor rekap TXT/XLSX berversi, cakupan SEP |
| M5 | `POST /api/v1/jobs` · `GET /api/v1/jobs/{job_id}` · `POST …/pause\|resume\|cancel\|retry-failed` · `GET …/events` (SSE) | Batch ekstraksi |
| M5 | `GET /api/v1/system/resources` | CPU, RAM, worker aktif |
| M5 | `GET /api/v1/documents/{document_id}/pages` · `/pages/{n}` | Teks & metadata per halaman |
| M6 | `GET /api/v1/doc-types` · `GET\|PUT /api/v1/rule-sets` · `GET /api/v1/documents/{document_id}/segments` | Taksonomi, aturan berversi, segmen dan klasifikasi |
| M7 | `GET /api/v1/documents/{document_id}/markdown` · `/extraction` | `text/markdown` dan `dprs.extraction/1` |
| M8 | `GET /api/v1/claims/{claim_id}/findings` | Temuan berversi (kelengkapan, identitas, rekonsiliasi) |
| M9 | `POST /api/v1/submissions/{submission_id}/bulk-confirm/preview` · `…/bulk-confirm` | Konfirmasi massal dengan pratinjau dan 5 pengaman (ADR-44) |
| M9 | `GET /api/v1/stats` · `POST /api/v1/reports` · `GET /api/v1/reports/{report_id}/file` | Dashboard & ekspor TXT/XLSX/CSV |
| M3/M9 | `GET\|PUT /api/v1/settings` | Pengaturan |
| M11 | `/api/v1/submissions/{submission_id}/admin-events` | BAST, BAKB, Tolak, Pengembalian |

Aturan lintas endpoint: kelas error M3 tersedia sejak M3.2 di `app/core/errors.py` dengan `detail` templat tetap dan field tambahan berupa ID atau kode saja; `SCAN_NOT_CANCELLABLE` membawa `scan_id` dan `scan_status` (bukan `status`, karena `status` adalah kode HTTP pada RFC 9457); field tambahan yang bertabrakan dengan anggota problem ditolak saat error dibuat. Pesan error (`detail`) tidak memuat No. SEP, No. RM, No. Kartu, nama pasien, atau nama file (invarian 5); log akses mencatat templat path tanpa query string (diterapkan M3.2, ARCHITECTURE §6.2); matriks data per kanal di ARCHITECTURE §6.2; tidak ada field atau status yang bermakna persetujuan atau kelayakan pembayaran (invarian 2). Rancangan endpoint M4 dan seterusnya difinalkan di Tahap 1 milestone masing-masing.

## Endpoint dokumentasi (M1)
- Swagger UI: `GET /api/v1/docs`
- OpenAPI JSON: `GET /api/v1/openapi.json` (salinan di `docs/openapi.json`, dicek otomatis oleh test)

## Riwayat perubahan
| Tanggal | Versi | Perubahan |
|---|---|---|
| 2026-12-09 | DRAF v0.1 | Konvensi API v1 dan endpoint M1 |
| 2026-12-10 | DRAF v0.2 | Rencana endpoint M3–M11 mengikuti ADR-40…49 |
| 2026-12-11 | DRAF v0.4 | Keputusan Tahap 1 M3: format URN problem mengikuti implementasi M1; `/fs/browse` tidak dibuat di M3; endpoint scan (`/scans`, pembatalan); profil terpilih server-side, ubah nama dan nonaktifkan profil; status pengajuan otomatis (tanpa endpoint ubah status); verifikasi integritas saat menyajikan PDF; kode error M3 lengkap; tanpa `Idempotency-Key` di M3; penugasan per pengajuan (ADR-50); setelah review PR #4: verifikasi integritas tanpa cache, sumber bersarang ditolak (`overlaps_existing`), perlindungan pengiriman ganda pengajuan |
| 2026-12-10 | DRAF v0.3 | Review PR #3: istilah `submissions` vs `claims`, kode error domain, dasar keputusan (`basis`, `basis_run_id`), pengajuan tertutup, nama file per lokasi, log akses tanpa query string |
| 2026-12-11 | DRAF v0.5 | M3.2: komponen health `audit_key`; kelas error M3 diterapkan; `SCAN_NOT_CANCELLABLE` memakai `scan_status`; log akses templat route diterapkan |
