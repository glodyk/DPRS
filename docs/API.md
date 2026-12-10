# DPRS — API

Status: DRAF v0.1. Spesifikasi lengkap dihasilkan otomatis oleh FastAPI (`/api/v1/openapi.json`) dan disalin ke `docs/openapi.json` setiap milestone.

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
| M3 | `POST /api/v1/sources` · `GET /api/v1/sources` | Daftarkan/list folder input |
| M3 | `POST /api/v1/sources/{source_id}/scan` | Scan rekursif |
| M3 | `GET /api/v1/fs/browse?path=` | Folder browser untuk UI (hanya lokal) |
| M3 | `GET /api/v1/documents` | Daftar + filter (`hospital_code`, `service_type`, `status`, `q`, `sep_number`) |
| M3 | `GET /api/v1/documents/{document_id}` | Metadata (DOCUMENT_STANDARD §2) |
| M3 | `GET /api/v1/documents/{document_id}/file` | Stream PDF sumber (dukung HTTP Range) |
| M4 | `POST /api/v1/jobs` · `GET /api/v1/jobs/{job_id}` | Buat batch (daftar `document_id` atau filter) / status |
| M4 | `POST /api/v1/jobs/{job_id}/pause|resume|cancel|retry-failed` | Kontrol batch |
| M4 | `GET /api/v1/jobs/{job_id}/events` | Progres via SSE |
| M4 | `GET /api/v1/system/resources` | CPU, RAM, worker aktif |
| M5 | `GET /api/v1/documents/{document_id}/markdown` | `text/markdown` |
| M5 | `GET /api/v1/documents/{document_id}/pages` · `/pages/{n}` | Teks & metadata per halaman |
| M7 | `GET /api/v1/stats` · `POST /api/v1/reports` · `GET /api/v1/reports/{report_id}/file` | Dashboard & ekspor TXT/XLSX/CSV |
| M7 | `GET|PUT /api/v1/settings` | Pengaturan |
| M5b/M8 | `/api/v1/doc-types`, `/api/v1/recaps` | Aturan kelengkapan, impor rekap |

## Endpoint dokumentasi (M1)
- Swagger UI: `GET /api/v1/docs`
- OpenAPI JSON: `GET /api/v1/openapi.json` (salinan di `docs/openapi.json`, dicek otomatis oleh test)
