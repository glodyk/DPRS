# DPRS — Document Standard (ID, Metadata, Markdown)

Status: DRAF v0.3 (revisi 2026-12-10 mengikuti ADR-40…46 dan review PR #3, sebelum ada implementasi atau konsumen; karena itu versi standar tetap) · Versi standar: `dprs.document/1`, `dprs.extraction/1` (rancangan M7)
Dokumen ini adalah **kontrak data** antara DPRS dan sistem lain (termasuk DESKON). Perubahan yang tidak kompatibel harus menaikkan versi mayor (`dprs.document/2`).

## 1. Identitas

### 1.1 `document_id`
- Format: **UUIDv7** (RFC 9562), string kanonik huruf kecil, mis. `01938a7e-5c1f-7b2a-9d4e-3f6a1b2c3d4e`.
- Alasan: standar terbuka (bisa disimpan sebagai tipe `uuid` di database mana pun, termasuk DESKON), unik global tanpa koordinasi, terurut waktu (indeks DB efisien), tidak membocorkan isi dokumen atau data pasien.
- Dibuat **sekali** saat DPRS pertama kali melihat konten PDF tersebut. **Tidak pernah berubah dan tidak pernah dipakai ulang**, walaupun dokumen diproses ulang, file dipindah, atau folder diganti nama.
- `document_id` **bukan** nomor SEP, bukan nama file, bukan hash. Nilai bisnis tersebut adalah metadata.

### 1.2 Aturan identitas dokumen (A-11, disetujui 2026-12-09)
| Situasi | Hasil |
|---|---|
| File sama (SHA-256 sama) dipindah/diganti nama | `document_id` **tetap**; lokasi baru dicatat dengan nama file barunya, lokasi lama ditandai `is_present=false` |
| Konten sama dengan nama file berbeda (di folder atau pengajuan lain) | Satu `document_id`; setiap nama dan lokasi tercatat sebagai `document_location` sendiri dan dapat ditelusuri |
| File sama ada di dua folder | Satu `document_id`, dua lokasi tercatat |
| File di path yang sama, isinya berubah | `document_id` **baru** (bukti berbeda); keduanya terhubung lewat `supersedes`; keterkaitan dengan episode lewat penugasan segmen (ADR-43) |
| Diproses ulang (DPI/OCR beda) | `document_id` tetap; `extraction.revision` naik |

Alasan: dalam konteks klaim, PDF yang direvisi RS adalah berkas bukti yang berbeda dan harus bisa diaudit terpisah.

Ketentuan yang ditegaskan user:
- SHA-256 adalah identifikasi konten PDF.
- UUIDv7 dibuat sekali ketika konten pertama kali didaftarkan.
- Konten identik yang dimasukkan kembali memakai `document_id` yang sudah ada (lookup berdasarkan SHA-256).
- Konten berubah → `document_id` baru.
- `document_id` tidak boleh mengandung informasi pasien maupun nomor SEP.
- **Tidak ada pemrosesan berulang tanpa kebutuhan:** dokumen dengan SHA-256 yang sudah berstatus `done` pada pengaturan ekstraksi yang sama dilewati saat membuat job. Proses ulang hanya terjadi bila diminta eksplisit (`force`) atau pengaturan ekstraksi berubah (`revision` naik).

### 1.3 Aturan konsistensi identitas & lokasi (catatan reviewer M1)
Aturan ini mengikat implementasi M3 (scan) dan M5 (ekstraksi), dan akan diuji di sana.

**a. UUIDv7 dan SHA-256 selalu konsisten**
- Tabel `documents` memiliki `UNIQUE(sha256)` dan `UNIQUE(document_id)`. Satu SHA-256 tidak mungkin memiliki dua `document_id`, dijamin oleh database dan bukan hanya oleh kode.
- Pendaftaran memakai *get-or-create* dalam satu transaksi di proses utama (single writer, ADR-05): cari berdasarkan `sha256`; jika ada, pakai `document_id` itu; jika tidak, buat UUIDv7 baru. Konflik `UNIQUE` (mis. dua scan bersamaan) diselesaikan dengan membaca ulang baris yang sudah ada, bukan membuat ID kedua.
- `document_id` dibuat **hanya** dari generator UUIDv7, tidak pernah diturunkan dari SHA-256, nama file, atau nomor SEP.

**b. Satu `document_id`, banyak `document_location`**
- Konten identik di beberapa folder/nama file = satu dokumen dengan beberapa baris `document_locations` (`UNIQUE(source_id, relative_path)`).
- **Nama file adalah atribut lokasi, bukan atribut dokumen.** `file_name` dan dugaan dari nama file/folder (`hints`) disimpan per lokasi (DATABASE §2.7). Tabel `documents` dan blok `file` di metadata hanya memuat atribut konten.
- Pemrosesan (OCR/Markdown) dilakukan **sekali per `document_id`**, berapa pun lokasinya. Job dibuat per dokumen, bukan per lokasi.

**c. File sumber berubah → identitas baru**
- Saat scan ulang, lokasi yang `size` atau `mtime`-nya berubah di-hash ulang. Jika SHA-256 berbeda, lokasi tersebut dipindahkan ke `document_id` baru (atau yang sudah ada bila konten baru itu pernah terdaftar). Dokumen lama tetap ada beserta hasilnya, dan dapat ditautkan lewat `supersedes`.
- Optimasi: jika `size` dan `mtime` sebuah lokasi tidak berubah, hash lama dipakai ulang agar scan ulang ribuan file tetap cepat. Pengguna dapat memaksa hash ulang penuh.
- Proteksi saat pemrosesan: worker memverifikasi SHA-256 file sebelum memproses. Jika berbeda dari yang terdaftar, item dihentikan dengan status `SOURCE_CHANGED` dan lokasi ditandai untuk scan ulang. Teks dari konten berbeda tidak pernah tersimpan di bawah `document_id` lama.

**d. File sumber dipindah atau dihapus**
- Hasil disimpan di `data/documents/<document_id>/`, terpisah dari lokasi sumber. Memindah atau menghapus PDF sumber **tidak** menghapus atau merusak hasil.
- Scan ulang menandai lokasi yang hilang `is_present = false` (tidak dihapus dari DB). Jika file yang sama ditemukan di tempat baru, lokasi baru ditambahkan ke `document_id` yang sama.
- `GET /documents/{id}/file` mengembalikan `410 Gone` dengan code `SOURCE_MISSING` bila tidak ada lokasi yang masih ada; metadata dan Markdown tetap dapat diakses.
- DPRS tidak pernah menghapus PDF sumber maupun hasil secara otomatis (lihat kebijakan retensi di Settings, nanti).

### 1.4 ID lain
`job_id`, `source_id`, `location_id`, `report_id`, `submission_id`, `episode_id`, `claim_id`, `segment_id`, `assignment_id`, `decision_id`, `event_id`, `profile_id`, `run_id`, `bulk_action_id`: juga UUIDv7. Tidak ada ID yang diturunkan dari nomor SEP, No. RM, nama file, atau hash. Kunci primer internal database boleh integer, tetapi **hanya UUID yang keluar dari API**.

### 1.5 Istilah
Istilah sama dengan DATABASE §2.2. Yang paling sering tertukar:
- **Pengajuan klaim** (`submission`, tabel `claim_submissions`): satu kiriman faskes untuk satu periode dan satu jenis klaim.
- **Berkas klaim** (`claim`, tabel `claims`): berkas **satu episode SEP di dalam satu pengajuan**. `claim_id` tidak pernah berarti pengajuan; satu pengajuan berisi banyak berkas.
- **Dokumen** (`document`): satu konten PDF (SHA-256). **Lokasi** (`location`): tempat dan nama file konten itu ditemukan.

## 2. Metadata dokumen
Nama field `snake_case`, bahasa Inggris; nilai enum berupa kode stabil (label Bahasa Indonesia hanya di UI). Struktur yang sama dipakai di respons API dan frontmatter Markdown.

`dprs.document/1` menggambarkan **satu file PDF** (unit 1 ADR-43). Nomor SEP, faskes, dan jenis layanan **bukan** atribut file: file bisa berisi beberapa SEP dan satu SEP bisa tersebar di beberapa file (ADR-40), sedangkan jenis klaim melekat pada pengajuan (ADR-42). Nama file dan nilai yang berasal dari nama file atau folder bergantung pada lokasi, sehingga muncul **per lokasi** di `locations[]`: `file_name` dan blok `hints` (dugaan beserta `origin`, invarian 6). Keterkaitan file dengan berkas klaim dinyatakan lewat `segments`.

Contoh berikut memakai nilai fiktif: satu konten yang ditemukan dengan dua nama file di dua pengajuan.

```json
{
  "schema": "dprs.document/1",
  "document_id": "01938a7e-5c1f-7b2a-9d4e-3f6a1b2c3d4e",
  "file": {
    "sha256": "9f2c…",
    "size_bytes": 785203,
    "page_count": 6
  },
  "locations": [
    {
      "location_id": "01938a71-…",
      "source_id": "01938a70-…",
      "submission_id": "01938a6f-…",
      "relative_path": "RSUD_CONTOH/RAWAT_JALAN/0001R0011025V000123.pdf",
      "file_name": "0001R0011025V000123.pdf",
      "is_present": true,
      "first_seen_at": "2026-12-09T09:58:12+07:00",
      "hints": {
        "sep_number": { "value": "0001R0011025V000123", "origin": "file_name" },
        "facility_code": { "value": "RSUD_CONTOH", "origin": "folder_name" },
        "service_type": { "value": "RJ", "origin": "folder_name" }
      }
    },
    {
      "location_id": "01938b02-…",
      "source_id": "01938b00-…",
      "submission_id": "01938aff-…",
      "relative_path": "SUSULAN/berkas_ulang.pdf",
      "file_name": "berkas_ulang.pdf",
      "is_present": true,
      "first_seen_at": "2026-12-20T08:10:00+07:00",
      "hints": {}
    }
  ],
  "segments": [
    {
      "segment_id": "01938a80-…",
      "page_from": 1,
      "page_to": 6,
      "doc_type": null,
      "origin": "m3_whole_file",
      "assignment": { "claim_id": "01938a81-…", "status": "proposed", "origin": "file_name", "confidence": 0.3 }
    }
  ],
  "processing": {
    "read_status": "ok",
    "revision": 1,
    "pages_native": 4,
    "pages_ocr": 2,
    "pages_failed": 0,
    "ocr_engine": "tesseract 5.x",
    "ocr_lang": "ind+eng",
    "processed_at": "2026-12-09T10:00:00+07:00",
    "run_id": "01938a90-…",
    "dprs_version": "0.1.0"
  },
  "flags": { "small_file": true },
  "created_at": "2026-12-09T09:58:12+07:00",
  "updated_at": "2026-12-09T10:00:00+07:00"
}
```

### Enum
| Field | Nilai |
|---|---|
| `claim_type` (pengajuan) | `RI` (rawat inap), `RJ` (rawat jalan); satu jenis per pengajuan (ADR-42) |
| `submission.kind` | `initial`, `supplement`, `correction`, `resubmission` |
| `submission.status` | `draft`, `open`, `in_review`, `closed` |
| `submission_link.kind` | `supplements`, `corrects`, `resubmits` |
| `hints.*.origin`, `sep_origin` | `file_name`, `folder_name`, `content`, `recap`, `manual` |
| `episode.sep_status` | `none`, `hint` (dari nama file/folder atau OCR yang belum dikonfirmasi), `confirmed` (rekap, aturan konfirmasi isi, atau petugas); hanya `confirmed` yang boleh dipakai ulang otomatis (DATABASE §2.9) |
| `episode_link.kind` | `merged_into`, `merge_reverted` (hanya lewat keputusan petugas) |
| `segment.origin` | `m3_whole_file`, `classifier`, `manual` |
| `assignment.status` | `proposed`, `confirmed`, `unassigned` |
| `assignment.origin` | `file_name`, `content_identifier`, `inherited`, `manual` |
| `processing.read_status` | `pending`, `ok`, `partial` (sebagian halaman gagal), `failed` |
| `page.method` | `native`, `ocr`, `none` |
| `field.value_status` | `ok`, `unreadable`, `candidate` (mis. kode ICD hasil pola, **tidak** tervalidasi terhadap master ICD) |
| `identity_check.outcome` | `match`, `mismatch`, `not_present`, `unreadable`, `needs_review` |
| `reconciliation.outcome` | `match`, `mismatch`, `not_available`, `not_in_recap`, `missing_file` |
| `completeness` | `not_assessed`, `complete`, `incomplete` |
| `claim.final_status` | `unreviewed` ("Belum dikonfirmasi"), `result_confirmed` ("Hasil pemeriksaan dikonfirmasi"), `returned` |
| `decision.action` | `confirm`, `override`, `mark_na`, `assign`, `split`, `merge` |

Tidak ada enum yang bermakna disetujui, layak bayar, atau keputusan pembayaran (invarian 2, ARCHITECTURE §3.2).

Aturan: waktu ISO 8601 dengan offset zona waktu; field tidak diketahui bernilai `null` (bukan string kosong); path absolut **tidak pernah** keluar dari API (hanya `relative_path` terhadap `source`).

## 3. Format Markdown
- Markdown final dibuat mulai **M7** (Structured Extraction), setelah teks halaman (M5) dan klasifikasi (M6) tersedia. Di M5 hanya ada teks dan metadata per halaman.
- Satu file per dokumen (file PDF), UTF-8, baris LF, disimpan di `data/documents/<document_id>/document.md`. Markdown **dibuat ulang dari tabel** (bukan sumber kebenaran), sehingga identik bila dibuat ulang dari data yang sama.
- Frontmatter YAML berisi subset metadata §2 (`schema`, `document_id`, `file.sha256`, `file.page_count`, `processing`). `file_name`, dugaan (`hints`), dan identitas pasien **tidak** ditulis di frontmatter. Isi halaman tentu memuat identitas sebagaimana tertulis di PDF; berkas ini disimpan lokal di `data/` dan hanya keluar lewat API lokal.
- Setiap halaman diawali heading `## PAGE n` dan komentar HTML berisi metadata halaman (`method`, `reason`, `dpi`, `chars`), sehingga sumber teks per halaman (native atau OCR) selalu terlihat. Mulai M6, komentar segmen menandai awal segmen dan jenis dokumennya.
- Teks halaman ditulis apa adanya. Bila tata letak kolom perlu dijaga (hasil `words_to_lines`), teks halaman ditempatkan dalam blok kode `text`; keputusan final di M7.

```markdown
---
schema: dprs.document/1
document_id: 01938a7e-5c1f-7b2a-9d4e-3f6a1b2c3d4e
sha256: 9f2c…
page_count: 3
read_status: partial
revision: 1
run_id: 01938a90-…
processed_at: 2026-12-09T10:00:00+07:00
dprs_version: 0.1.0
---

# DOCUMENT EXTRACTION

<!-- dprs:segment id=01938a80-… pages=1-2 doc_type=sep confidence=0.95 -->
## PAGE 1
<!-- dprs:page n=1 method=native reason=text_layer_ok chars=1532 -->
…teks asli…

## PAGE 2
<!-- dprs:page n=2 method=ocr reason=image_dominant dpi=300 confidence=87.4 -->
…teks OCR…

<!-- dprs:segment id=01938a82-… pages=3-3 doc_type=unknown confidence=0.0 -->
## PAGE 3
<!-- dprs:page n=3 method=none status=failed reason=timeout -->
> [TEKS TIDAK DAPAT DIEKSTRAK]
```
Larangan: tidak menambahkan ringkasan, interpretasi, atau teks yang tidak ada di PDF.

## 4. Keluaran terstruktur `dprs.extraction/1` (rancangan M7)
JSON per dokumen di `data/documents/<document_id>/extraction.json`, dibuat ulang dari tabel fakta. Berisi **fakta saja**, tanpa temuan dan tanpa keputusan.

```json
{
  "schema": "dprs.extraction/1",
  "document_id": "01938a7e-…",
  "run_ids": { "extraction": "…", "classification": "…", "fields": "…" },
  "pages": [
    { "page_no": 1, "method": "native", "reason": "text_layer_ok", "doc_type": "sep", "confidence": 0.95, "evidence": ["title:SURAT ELEGIBILITAS PESERTA"] },
    { "page_no": 2, "method": "ocr", "reason": "image_dominant", "doc_type": "sep", "confidence": 0.6, "evidence": ["inherited_from:1"] }
  ],
  "segments": [ { "segment_id": "…", "page_from": 1, "page_to": 2, "doc_type": "sep" } ],
  "fields": [
    { "field_id": "…", "page_no": 1, "segment_id": "…", "field_key": "sep_number", "raw_value": "…", "normalized_value": "…", "value_status": "ok", "method": "native", "confidence": 1.0 },
    { "field_id": "…", "page_no": 4, "segment_id": "…", "field_key": "icd10_candidate", "raw_value": "…", "value_status": "candidate", "method": "ocr", "confidence": 0.7 }
  ],
  "extraction_warnings": [
    { "page_no": 2, "code": "ocr_used", "message_key": "verify_numbers_against_source" }
  ]
}
```
Aturan:
- Setiap field membawa halaman dan segmen sumbernya; semua kemunculan identitas disimpan (bukan hanya yang pertama).
- Kode ICD hasil pola selalu `candidate` dan tidak pernah diberi status tervalidasi (ADR-47).
- `extraction_warnings` hanya peringatan kualitas ekstraksi (OCR dipakai, nilai tidak lolos format, halaman tanpa teks). Aturan kelengkapan, identitas, dan rekonsiliasi adalah temuan M8 dan **tidak** masuk berkas ini.

## 5. Redaksi status dan privasi keluaran
- Status akhir berkas memakai redaksi "Belum dikonfirmasi" atau "Hasil pemeriksaan dikonfirmasi". Laporan dan API tidak memakai istilah disetujui, layak bayar, atau keputusan pembayaran (invarian 2).
- Laporan memisahkan kolom **temuan sistem** dan kolom **keputusan petugas**; setiap temuan membawa rujukan halaman atau baris rekap (invarian 4).
- Nama file keluaran (Markdown, JSON, ekspor) memakai `document_id`, `submission_id`, atau `report_id`, tidak pernah No. SEP, No. RM, nama pasien, atau nama file sumber (invarian 5).
- `file_name` dan `relative_path` di metadata ini ditujukan untuk UI lokal petugas lewat API lokal. Nilai tersebut tidak ditulis ke log, `audit_events`, pesan error, frontmatter Markdown, `dprs.extraction/1`, nama file keluaran, maupun ekspor laporan. Matriks lengkap: ARCHITECTURE §6.2.
- Keputusan petugas yang muncul di API membawa `basis_run_id`; konfirmasi atas run lama tidak ditampilkan sebagai konfirmasi run terbaru (DATABASE §2.11).

## 6. Riwayat perubahan
| Tanggal | Versi | Perubahan |
|---|---|---|
| 2026-12-09 | DRAF v0.1 | ID, metadata, Markdown `dprs.document/1` |
| 2026-12-10 | DRAF v0.2 | Mengikuti ADR-40…46: `locations`, `hints` ber-origin, `segments`, `read_status`, enum, `dprs.extraction/1` |
| 2026-12-10 | DRAF v0.3 | Review PR #3: `file_name` dan `hints` pindah ke tiap lokasi (konten sama dengan nama berbeda tetap satu `document_id`); istilah pengajuan vs berkas klaim (§1.5); `location_id`; enum `sep_status` dan `episode_link.kind`; aturan privasi metadata UI (§5) |

