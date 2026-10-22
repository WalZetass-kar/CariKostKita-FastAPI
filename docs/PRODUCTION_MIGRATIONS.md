# Migration SQL untuk Production

Status per 22 Oktober 2026 — hasil probe langsung ke production
Project A (`gtnsmljlztypqefhojjn`) memakai kunci **anon** (aman: fungsi-fungsi
ini menolak pemanggil anonim, jadi probe tidak menulis apa pun).

## Ringkasan

| Item | Status |
| --- | --- |
| `supabase_landing_settings_revision.sql` | ✅ **sudah dijalankan operator** — `ensure_platform_settings_revision()` mengembalikan `revision: 3`, `set_platform_settings` men-stamp `revision: 4` dan nilainya mengalir ke API publik |
| `supabase_admin_kost_delete.sql` | ✅ **sudah dijalankan operator** — versi lama diganti versi perbaikan + hotfix |
| `supabase_admin_kost_delete_hotfix.sql` | ✅ **sudah dijalankan operator** (22 Okt 2026) — terverifikasi di produksi (lihat di bawah) |
| `supabase_landing_realtime.sql` | ⏳ opsional, belum dijalankan |

## Fungsi yang sudah ada di production

| Fungsi | Status |
| --- | --- |
| `current_app_user_id()` | ada |
| `current_app_role()` | ada |
| `is_app_staff()` | ada |
| `is_app_super_admin()` | ada |
| `provision_app_user(p_name)` | ada |
| `ensure_platform_settings_revision()` | ✅ **ada** (dipasang 22 Okt 2026) |
| `get_platform_settings()` | ✅ **versi baru** — mengembalikan `_revision` & `_updated_at` |
| `set_platform_settings(p_settings)` | ✅ **versi baru** — men-stamp `_revision` dari sequence |
| `admin_delete_kosts(p_kost_ids, p_reason)` | ✅ **sudah diperbaiki** — menghapus banyak listing dalam satu statement (diverifikasi produksi) |
| `admin_delete_kost(p_kost_id, p_reason)` | ada (memakai fungsi yang sama) |
| `admin_update_kost_status(p_kost_id, p_status)` | ada |
| `admin_moderate_user(...)` | ada |
| `submit_app_review(...)` | ada |
| `review_kost_report(...)` | ada |
| `review_owner_verification_application(...)` | ada |
| `owner_favorite_count_for_current_app_user()` | ada |
| `resubmit_kost_for_current_app_user(...)` | ada |
| `update_my_kost_status_for_current_app_user(...)` | ada |

## ✅ Hotfix `supabase_admin_kost_delete_hotfix.sql` — sudah dijalankan & terverifikasi

Status: **selesai** (22 Okt 2026).

Verifikasi di produksi memakai dua baris kost uji yang dibuat khusus lalu
dihapus melalui satu permintaan `POST /api/v1/admin/kosts/bulk-delete` —
tepat jalur yang dulu memicu `P0003`:

```json
{
  "deleted": true,
  "count": 2,
  "requested": 2,
  "mode": "rpc",
  "fallback_reason": null,
  "message": "Berhasil menghapus 2 listing kost."
}
```

`mode: "rpc"` dengan `fallback_reason: null` membuktikan fungsi SQL kini
menangani multi-row delete, dan sisa baris uji di database tinggal 0.

Bagian di bawah ini dipertahankan sebagai catatan sebab-akar.

### Gejalanya (sebelum hotfix)

Hapus massal listing kost dari Dashboard Admin **tidak pernah memakai jalur
atomik**. Respons API selalu:

```json
{ "mode": "fallback", "fallback_reason": "P0003: query returned more than one row" }
```

Jalur manual (fallback) tidak bisa menghapus baris milik pengguna lain —
pesan percakapan, chat, laporan — sehingga listing kost yang punya percakapan
gagal dihapus dengan error `409 KOST_DELETE_MIGRATION_REQUIRED`.

### Akar masalahnya

Fungsi `admin_delete_kosts` memakai:

```sql
DELETE FROM public.kosts WHERE id = ANY(p_kost_ids) RETURNING id INTO v_deleted;
```

`RETURNING ... INTO` di PL/pgSQL mengisi **variabel skalar**, jadi PostgreSQL
melempar `P0003: query returned more than one row` begitu lebih dari satu baris
terhapus. Fungsinya sendiri benar; hanya pemanggilan massal yang tidak pernah
sampai ke sana.

### Perbaikannya

Bungkus `DELETE` dalam CTE lalu agregasi id-nya dengan `array_agg`, sehingga
tidak pernah lebih dari satu baris:

```sql
WITH deleted_kost_rows AS (
    DELETE FROM public.kosts WHERE id = ANY(p_kost_ids) RETURNING id
)
SELECT COALESCE(array_agg(deleted_kost_rows.id), ARRAY[]::bigint[])
  INTO v_deleted
  FROM deleted_kost_rows;
```

### Cara menjalankan

Supabase Dashboard → project **Project A** (`gtnsmljlztypqefhojjn`) →
**SQL Editor** → New query → paste isi `supabase_admin_kost_delete_hotfix.sql`
→ **Run**.

Berkas tersebut sudah berisi self-test yang memakai daftar id yang pasti tidak
ada (`-1, -2, -3`), jadi tidak menghapus data apa pun, dan `NOTIFY pgrst,
'reload schema';` agar plan PostgREST dimuat ulang.

Nilai yang diharapkan di SQL Editor:

```
NOTICE:  OK: hapus massal banyak baris tidak melempar P0003.
```

### Verifikasi setelah dijalankan

Hapus beberapa listing dari Dashboard Admin, lalu periksa respons API:

```json
{ "deleted": true, "count": 3, "mode": "rpc", "fallback_reason": null }
```

`mode` harus `"rpc"`. Kalau masih `"fallback"`, `fallback_reason` sekarang
berisi penyebabnya (dulu errornya disembunyikan).

## ⏳ `supabase_landing_realtime.sql` — OPSIONAL

Menambahkan `platform_settings`, `advertisements`, dan `application_releases` ke
publikasi `supabase_realtime` + policy baca publik. Tanpa ini, channel Broadcast
tetap bekerja (itu jalur utama), tetapi `postgres_changes` tidak.

## Catatan operasional

**Plan PostgREST bisa basi sesaat setelah fungsi dibuat atau diganti.**
PostgREST menyimpan plan untuk signature fungsi; ketika plan itu dibuat
sebelum migrasi selesai, pemanggilan pertama bisa gagal dengan
`malformed array literal`. Plan diperbarui saat dipakai, jadi pemanggilan
kedua berhasil. FastAPI karena itu kini mencoba RPC **dua kali** sebelum
turun ke jalur manual, dan alasannya dilaporkan di `fallback_reason`.

Kalau `fallback_reason` memuat "malformed array literal", jalankan:

```sql
NOTIFY pgrst, 'reload schema';
```

## Cara menjalankan

Semua migration idempotent (`CREATE OR REPLACE` + guard), jadi aman dijalankan
berulang kali. Setelah migration diterapkan, backend tidak perlu di-deploy
ulang: FastAPI memakai RPC bila tersedia dan turun ke jalur manual bila belum
(responsnya melaporkan lewat `mode: "rpc"` atau `mode: "fallback"`).
