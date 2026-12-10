# DPRS — API

Status: DRAF v0.3 (rencana endpoint disesuaikan dengan ADR-40…49 dan roadmap sementara, direvisi setelah review PR #3, 2026-12-10). Spesifikasi lengkap dihasilkan otomatis oleh FastAPI (`/api/v1/openapi.json`) dan disalin ke `docs/openapi.json` setiap milestone.

## Konvensi
- Prefix berversi: **`/api/v1`**. Perubahan yang merusak kompatibilitas → `/api/v2`; v1 dipertahankan selama masa transisi.
- JSON, `snake_case`, ID berupa UUID string, waktu ISO 8601 dengan offset.
- Error memakai format **RFC 9457 `application/problem+json`**: `{ "type", "title", "status", "detail", "code" }`, dengan `code` stabil (mis. `NOT_FOUND`, `VALIDATION_ERROR`, `INTERNAL_ERROR`) dan `type` berupa URN `urn:dprs:problem:<code>`. Error 500 tidak pernah membocorkan detail internal.
- Daftar memakai `?limit=&cursor=` dan respons `{ "items": [...], "next_cursor": null }`.
- Frontend DPRS dan DESKON memakai **API yang sama**. Tidak ada API khusus UI yang diam-diam berbeda.
- **Istilah** (sama dengan DATABASE §2.2): `submissions` = **pengajuan klaim** (tabel `claim_submissions`). `claims` = **berkas klaim**, yaitu berkas satu episode SEP di dalam satu pengajuan (tabel `claims`); `claims` **bukan** pengajuan klaim. `documents` = konten PDF; nama file ada di `locations[]`.
- Kode error domain yang direncanakan (M3): `SUBMISSION_CLOSED` (409, pengajuan tertutup menolak perubahan, DATABASE §2.8), `PROFILE_REQUIRED` (409, belum ada profil petugas aktif, ADR-46), `STALE_BASIS` (409, dasar keputusan bukan versi pemeriksaan yang berlaku, DATABASE §2.11), `AUDIT_KEY_UNAVAILABLE` (503, kunci HMAC hilang/tidak cocok, ARCHITECTURE §6.1).
- Autentikasi: tidak ada saat bind ke `127.0.0.1`. Bila suatu saat dibuka ke jaringan untuk DESKON, wajib token (`Authorization: Bearer`), lihat INTEGRATION.md.

## Endpoint per milestone
| Milestone | Method & path | Fungsi |
|---|---|---|
| M1 ✅ | `GET /api/v1/health` | Status keseluruhan + komponen `database` (engine, versi DuckDB, versi skema, memory_limit, threads, writer_running) dan `tesseract` (versi, bahasa terpasang/kurang). `200` untuk `ok`/`degraded`, `503` bila database/writer gagal |
| M1 ✅ | `GET /api/v1/system/info` | `service: "dprs"`, `version`, `api_version`, `document_schema: "dprs.document/1"`, `instance_id`, `capabilities: [...]` |
| M1 ✅ | `POST /api/v1/system/snapshots` | Snapshot konsisten database (`{"format": "duckdb"|"parquet"}`) → `201` dengan `snapshot_id`, `location` relatif terhadap data dir, `files` |
| M3 | `GET|POST /api/v1/reviewer-profiles` · `POST /api/v1/reviewer-profiles/{id}/activate` | Profil petugas lokal (ADR-46); keputusan ditolak tanpa profil aktif |
| M3 | `GET|POST /api/v1/facilities` | Daftar faskes |
| M3 | `GET|POST /api/v1/submissions` · `GET /api/v1/submissions/{submission_id}` | Pengajuan klaim (satu `claim_type`), `kind`, induk via `submission_links`; `POST …/{id}/close` (status akhir, tidak dapat dibuka kembali; perubahan berikutnya → `409 SUBMISSION_CLOSED`) |
| M3 | `POST /api/v1/submissions/{submission_id}/sources` · `POST /api/v1/sources/{source_id}/scan` | Daftarkan folder ke pengajuan, scan rekursif |
| M3 | `GET /api/v1/fs/browse?path=` | Folder browser untuk UI (hanya lokal) |
| M3 | `GET /api/v1/submissions/{submission_id}/claims` · `GET /api/v1/claims/{claim_id}` | **Berkas klaim** per pengajuan (satu episode SEP per berkas), segmen dan riwayat penugasannya, status turunan; `final_status` disertai `basis_run_id` dan, bila konfirmasi lama tidak lagi berlaku, `previous_decision_id` |
| M3 | `GET /api/v1/documents` · `GET /api/v1/documents/{document_id}` | Daftar file + filter (`submission_id`, `read_status`, `q` atas nama file di lokasi); metadata DOCUMENT_STANDARD §2 dengan `locations[]` (nama file per lokasi, untuk UI lokal) |
| M3 | `GET /api/v1/documents/{document_id}/file` | Stream PDF sumber (dukung HTTP Range) |
| M3 | `POST /api/v1/decisions` · `GET /api/v1/decisions?target_type=&target_id=` | Keputusan petugas append-only (ADR-44): wajib profil aktif, `target`, `action`, dan `basis` (ID temuan/penugasan/episode yang dilihat + `run_id`); M3 memakai `assign`/`confirm` atas penugasan segmen dan `merge` atas episode. Setiap keputusan menulis audit event dengan `decision_id` yang sama |
| M3 | `GET /api/v1/audit-events?entity_type=&entity_id=` | Audit trail (tanpa nilai identitas dan nama file; HMAC + `hmac_key_version`, ADR-45) |
| M4 | `POST /api/v1/submissions/{submission_id}/recaps` · `GET /api/v1/recaps/{import_id}` | Impor rekap TXT/XLSX berversi, cakupan SEP |
| M5 | `POST /api/v1/jobs` · `GET /api/v1/jobs/{job_id}` · `POST …/pause|resume|cancel|retry-failed` · `GET …/events` (SSE) | Batch ekstraksi |
| M5 | `GET /api/v1/system/resources` | CPU, RAM, worker aktif |
| M5 | `GET /api/v1/documents/{document_id}/pages` · `/pages/{n}` | Teks & metadata per halaman |
| M6 | `GET /api/v1/doc-types` · `GET|PUT /api/v1/rule-sets` · `GET /api/v1/documents/{document_id}/segments` | Taksonomi, aturan berversi, segmen dan klasifikasi |
| M7 | `GET /api/v1/documents/{document_id}/markdown` · `/extraction` | `text/markdown` dan `dprs.extraction/1` |
| M8 | `GET /api/v1/claims/{claim_id}/findings` | Temuan berversi (kelengkapan, identitas, rekonsiliasi) |
| M9 | `POST /api/v1/submissions/{submission_id}/bulk-confirm/preview` · `…/bulk-confirm` | Konfirmasi massal dengan pratinjau dan 5 pengaman (ADR-44) |
| M9 | `GET /api/v1/stats` · `POST /api/v1/reports` · `GET /api/v1/reports/{report_id}/file` | Dashboard & ekspor TXT/XLSX/CSV |
| M3/M9 | `GET|PUT /api/v1/settings` | Pengaturan |
| M11 | `/api/v1/submissions/{submission_id}/admin-events` | BAST, BAKB, Tolak, Pengembalian |

Aturan lintas endpoint: pesan error (`detail`) tidak memuat No. SEP, No. RM, No. Kartu, nama pasien, atau nama file (invarian 5); log akses mencatat templat path tanpa query string; matriks data per kanal di ARCHITECTURE §6.2; tidak ada field atau status yang bermakna persetujuan atau kelayakan pembayaran (invarian 2). Rancangan endpoint M4 dan seterusnya difinalkan di Tahap 1 milestone masing-masing.

## Endpoint dokumentasi (M1)
- Swagger UI: `GET /api/v1/docs`
- OpenAPI JSON: `GET /api/v1/openapi.json` (salinan di `docs/openapi.json`, dicek otomatis oleh test)

## Riwayat perubahan
| Tanggal | Versi | Perubahan |
|---|---|---|
| 2026-12-09 | DRAF v0.1 | Konvensi API v1 dan endpoint M1 |
| 2026-12-10 | DRAF v0.2 | Rencana endpoint M3–M11 mengikuti ADR-40…49 |
| 2026-12-10 | DRAF v0.3 | Review PR #3: istilah `submissions` vs `claims`, kode error domain, dasar keputusan (`basis`, `basis_run_id`), pengajuan tertutup, nama file per lokasi, log akses tanpa query string |
