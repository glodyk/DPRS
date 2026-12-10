# DPRS — Document Standard (ID, Metadata, Markdown)

Status: DRAF v0.1 · Versi standar: `dprs.document/1`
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
| File sama (SHA-256 sama) dipindah/diganti nama | `document_id` **tetap**; lokasi diperbarui |
| File sama ada di dua folder | Satu `document_id`, dua lokasi tercatat |
| File di path yang sama, isinya berubah | `document_id` **baru** (bukti berbeda); keduanya terhubung lewat `sep_number` dan `supersedes` |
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
Aturan ini mengikat implementasi M3 (scan) dan M4 (pemrosesan), dan akan diuji di sana.

**a. UUIDv7 dan SHA-256 selalu konsisten**
- Tabel `documents` memiliki `UNIQUE(sha256)` dan `UNIQUE(document_id)`. Satu SHA-256 tidak mungkin memiliki dua `document_id`, dijamin oleh database dan bukan hanya oleh kode.
- Pendaftaran memakai *get-or-create* dalam satu transaksi di proses utama (single writer, ADR-05): cari berdasarkan `sha256`; jika ada, pakai `document_id` itu; jika tidak, buat UUIDv7 baru. Konflik `UNIQUE` (mis. dua scan bersamaan) diselesaikan dengan membaca ulang baris yang sudah ada, bukan membuat ID kedua.
- `document_id` dibuat **hanya** dari generator UUIDv7, tidak pernah diturunkan dari SHA-256, nama file, atau nomor SEP.

**b. Satu `document_id`, banyak `document_location`**
- Konten identik di beberapa folder/nama file = satu dokumen dengan beberapa baris `document_locations` (`UNIQUE(source_id, relative_path)`).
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
`job_id`, `source_id`, `report_id`: juga UUIDv7. Kunci primer internal database boleh integer, tetapi **hanya UUID yang keluar dari API**.

## 2. Metadata dokumen
Nama field `snake_case`, bahasa Inggris; nilai enum berupa kode stabil (label Bahasa Indonesia hanya di UI). Struktur yang sama dipakai di respons API dan frontmatter Markdown.

```json
{
  "schema": "dprs.document/1",
  "document_id": "01938a7e-5c1f-7b2a-9d4e-3f6a1b2c3d4e",
  "file": {
    "sha256": "9f2c…",
    "size_bytes": 785203,
    "page_count": 6,
    "file_name": "0001R0011025V000123.pdf"
  },
  "source": {
    "source_id": "01938a70-…",
    "relative_path": "RSUD_KEDIRI/RAWAT_JALAN/0001R0011025V000123.pdf"
  },
  "classification": {
    "hospital_code": "RSUD_KEDIRI",
    "hospital_name": "RSUD Kediri",
    "service_type": "RJ",
    "sep_number": "0001R0011025V000123",
    "metadata_origin": "folder_name"
  },
  "processing": {
    "status": "done",
    "revision": 1,
    "pages_native": 4,
    "pages_ocr": 2,
    "pages_failed": 0,
    "ocr_engine": "tesseract 5.x",
    "ocr_lang": "ind+eng",
    "dpi": 300,
    "processed_at": "2026-12-09T10:00:00+07:00",
    "dprs_version": "0.1.0"
  },
  "flags": { "suspicious_small_file": true },
  "created_at": "2026-12-09T09:58:12+07:00",
  "updated_at": "2026-12-09T10:00:00+07:00"
}
```

### Enum
| Field | Nilai |
|---|---|
| `service_type` | `RJ` (rawat jalan), `RI` (rawat inap), `UNKNOWN` |
| `processing.status` | `discovered`, `queued`, `processing`, `done`, `partial` (sebagian halaman gagal), `failed` |
| `page.method` | `native`, `ocr`, `none` |
| `metadata_origin` | `folder_name`, `file_name`, `manual` |

Aturan: waktu ISO 8601 dengan offset zona waktu; field tidak diketahui bernilai `null` (bukan string kosong); path absolut **tidak pernah** keluar dari API (hanya `relative_path` terhadap `source`).

## 3. Format Markdown
- Satu file per dokumen, UTF-8, baris LF.
- Frontmatter YAML berisi subset metadata di atas (`schema`, `document_id`, `file`, `classification`, `processing`).
- Setiap halaman diawali heading `## PAGE n` dan komentar HTML berisi metadata halaman, sehingga dapat diurai mesin.

```markdown
---
schema: dprs.document/1
document_id: 01938a7e-5c1f-7b2a-9d4e-3f6a1b2c3d4e
sha256: 9f2c…
page_count: 3
hospital_code: RSUD_KEDIRI
service_type: RJ
sep_number: 0001R0011025V000123
revision: 1
processed_at: 2026-12-09T10:00:00+07:00
dprs_version: 0.1.0
---

# DOCUMENT EXTRACTION

## PAGE 1
<!-- dprs:page n=1 method=native chars=1532 -->
…teks asli…

## PAGE 2
<!-- dprs:page n=2 method=ocr confidence=87.4 dpi=300 -->
…teks OCR…

## PAGE 3
<!-- dprs:page n=3 method=none status=failed reason=timeout -->
> [TEKS TIDAK DAPAT DIEKSTRAK]
```
Larangan: tidak menambahkan ringkasan, interpretasi, atau teks yang tidak ada di PDF.
