# DPRS — Strategi Integrasi dengan DESKON

Status: DRAF v0.1

## Prinsip
1. DPRS adalah **layanan pemrosesan dokumen mandiri**: repo, database, dan storage sendiri.
2. DESKON hanya berinteraksi lewat **API v1 DPRS** dan standar `dprs.document/1`. Tidak ada akses langsung ke database DuckDB atau folder data DPRS, begitu pula sebaliknya.
3. DPRS **tidak mengenal** konsep internal DESKON. Satu-satunya pengikat adalah `document_id` (dan opsional `external_ref` dari DESKON, lihat Fase 2).
4. Repo DESKON tidak diubah sampai integrasi benar-benar dimulai.
5. **Batas fungsi (ADR-47, 2026-12-10):** DPRS menangani pemeriksaan administrasi berkas (fakta ekstraksi, klasifikasi, kelengkapan, konsistensi identitas, rekonsiliasi rekap yang setara, konfirmasi petugas atas hasil DPRS). Aturan klinis dan koding tidak dibuat di DPRS sampai Q-25 terjawab; DPRS cukup menyediakan fakta (field, kandidat kode berstatus `candidate`) lewat API.
6. Yang dapat dibaca DESKON lewat API: fakta, temuan, dan keputusan petugas, masing-masing terpisah (ADR-44). Konfirmasi petugas di DPRS **bukan** keputusan kelayakan atau pembayaran klaim (invarian 2).

## Fase
| Fase | Isi | Yang perlu disiapkan di DPRS |
|---|---|---|
| **0 — Sekarang** | DPRS standalone, `127.0.0.1` | API berversi, `document_id` stabil, standar metadata & Markdown, `system/info`. (Sudah masuk M1–M7, tanpa biaya tambahan berarti.) |
| **1 — Baca** | DESKON membaca hasil: daftar dokumen, metadata, Markdown, PDF via `document_id`. DESKON menyimpan `document_id` + snapshot metadata yang dibutuhkan. | Token API opsional (`DPRS_API_TOKEN`), opsi bind ke alamat lain bila DESKON beda mesin. |
| **2 — Perintah** | DESKON membuat job (`POST /jobs`) untuk folder/berkas tertentu, menyertakan `external_ref` (ID milik DESKON) yang disimpan apa adanya oleh DPRS. | Field `external_ref` di dokumen/job; idempotency key pada `POST /jobs`. |
| **3 — Notifikasi** (opsional) | DPRS memanggil webhook DESKON saat job/dokumen selesai. Alternatif lebih sederhana: DESKON polling `GET /documents?updated_since=`. | Mulai dari polling; webhook hanya jika perlu. |

## Hal yang sengaja **tidak** dibuat sekarang
Token/auth, webhook, `external_ref`, multi-user, message broker, SDK klien. Semuanya ditambahkan saat fase terkait dimulai. Desain saat ini cukup untuk menambahkannya tanpa merombak.

## Keamanan saat integrasi
Membuka DPRS ke jaringan berarti data medis bisa diakses dari luar laptop. Syarat minimum: token wajib, bind ke alamat spesifik (bukan `0.0.0.0` tanpa alasan), dan log akses. Bila DESKON berjalan di server lain, perlu TLS atau terowongan aman.

## Referensi DESKON (hanya untuk kompatibilitas, per 2026-12-09)
- Repository terpisah: `deskon-bpjs-claim-review` (tidak disentuh oleh DPRS).
- Dev: WSL2 Ubuntu 22.04.5, VS Code via WSL.
- Frontend: Next.js + TypeScript + Tailwind. Database: PostgreSQL 14+. Backend API: framework belum final.
- Target deployment: **belum ditetapkan**. Tidak diasumsikan DPRS dan DESKON berjalan dalam satu deployment.

Implikasi kompatibilitas:
- `document_id` UUIDv7 dapat disimpan di kolom PostgreSQL tipe `uuid` tanpa konversi.
- Kontrak via HTTP + OpenAPI, sehingga tidak bergantung pada framework backend DESKON nanti; tipe TypeScript dapat dibangkitkan dari `docs/openapi.json`.
- DPRS harus dapat berjalan di Windows maupun Linux/WSL2.

## Pertanyaan terbuka
- **[Q-25]** Data apa dari DPRS yang nanti dibutuhkan DESKON (fakta, temuan, keputusan petugas, teks penuh)? Fungsi apa yang sudah dimiliki DESKON (verifikasi klinis/koding, BAST/BAKB)? Jawaban ini menentukan apakah M11 cukup menyediakan data lewat API dan apakah ADR-47 tetap berlaku.
