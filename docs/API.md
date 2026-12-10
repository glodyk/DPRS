# DPRS — API

Status: DRAF v0.2 (rencana endpoint disesuaikan dengan ADR-40…49 dan roadmap sementara, 2026-12-10). Spesifikasi lengkap dihasilkan otomatis oleh FastAPI (`/api/v1/openapi.json`) dan disalin ke `docs/openapi.json` setiap milestone.

## Konvensi
- Prefix berversi: **`/api/v1`**. Perubahan yang merusak kompatibilitas → `/api/v2`; v1 dipertahankan selama masa transisi.
- JSON, `snake_case`, ID berupa UUID string, waktu ISO 8601 dengan offset.
- Error memakai format **RFC 9457 `application/problem+json`**: `{ "type", "title", "status", "detail", "code" }`, dengan `code` stabil (mis. `NOT_FOUND`, `VALIDATION_ERROR`, `INTERNAL_ERROR`) dan `type` berupa URN `urn:dprs:problem:<code>`. Error 500 tidak pernah membocorkan detail internal.
- Daftar memakai `?limit=&cursor=` dan respons `{ "items": [...], "next_cursor": null }`.
- Frontend DPRS dan DESKON memakai **API yang sama**. Tidak ada API khusus UI yang diam-diam berbeda.
- Autentikasi: tidak ada saat bind ke `127.0.0.1`. Bila suatu saat dibuka ke jaringan untuk DESKON, wajib token (`Authorization: Bearer`), lihat INTEGRATION.md.

## Endpoint per milestone
| Milestone | Method & path | Fungsi |
|---|---|---|
| M1 ✅ | `GET /api/v1/health` | Status keseluruhan + komponen `database` (engine, versi DuckDB, versi skema, memory_limit, threads, writer_running) dan `tesseract` (versi, bahasa terpasang/kurang). `200` untuk `ok`/`degraded`, `503` bila database/writer gagal |
| M1 ✅ | `GET /api/v1/system/info` | `service: "dprs"`, `version`, `api_version`, `document_schema: "dprs.document/1"`, `instance_id`, `capabilities: [...]` |
| M1 ✅ | `POST /api/v1/system/snapshots` | Snapshot konsisten database (`{"format": "duckdb"|"parquet"}`) → `201` dengan `snapshot_id`, `location` relatif terhadap data dir, `files` |
| M3 | `GET|POST /api/v1/reviewer-profiles` · `POST /api/v1/reviewer-profiles/{id}/activate` | Profil petugas lokal (ADR-46); keputusan ditolak tanpa profil aktif |
| M3 | `GET|POST /api/v1/facilities` | Daftar faskes |
| M3 | `GET|POST /api/v1/submissions` · `GET /api/v1/submissions/{submission_id}` | Pengajuan (satu `claim_type`), `kind`, induk via `submission_links`; `POST …/{id}/close` |
| M3 | `POST /api/v1/submissions/{submission_id}/sources` · `POST /api/v1/sources/{source_id}/scan` | Daftarkan folder ke pengajuan, scan rekursif |
| M3 | `GET /api/v1/fs/browse?path=` | Folder browser untuk UI (hanya lokal) |
| M3 | `GET /api/v1/submissions/{submission_id}/claims` · `GET /api/v1/claims/{claim_id}` | Berkas per pengajuan, segmen dan penugasannya, status turunan |
| M3 | `GET /api/v1/documents` · `GET /api/v1/documents/{document_id}` | Daftar file + filter (`submission_id`, `read_status`, `q` atas nama file); metadata DOCUMENT_STANDARD §2 |
| M3 | `GET /api/v1/documents/{document_id}/file` | Stream PDF sumber (dukung HTTP Range) |
| M3 | `POST /api/v1/decisions` · `GET /api/v1/decisions?target_type=&target_id=` | Keputusan petugas append-only (ADR-44) |
| M3 | `GET /api/v1/audit-events?entity_type=&entity_id=` | Audit trail (tanpa nilai identitas, ADR-45) |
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

Aturan lintas endpoint: pesan error (`detail`) tidak memuat No. SEP, No. RM, No. Kartu, nama pasien, atau nama file (invarian 5); tidak ada field atau status yang bermakna persetujuan atau kelayakan pembayaran (invarian 2). Rancangan endpoint M4 dan seterusnya difinalkan di Tahap 1 milestone masing-masing.

## Endpoint dokumentasi (M1)
- Swagger UI: `GET /api/v1/docs`
- OpenAPI JSON: `GET /api/v1/openapi.json` (salinan di `docs/openapi.json`, dicek otomatis oleh test)
