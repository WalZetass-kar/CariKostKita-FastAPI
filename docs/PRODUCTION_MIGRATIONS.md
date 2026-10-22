# Migration SQL yang Menunggu Dijalankan (Production)

Status per 22 Oktober 2026 — hasil probe langsung ke production
Project A (`gtnsmljlztypqefhojjn`) memakai kunci **anon** (aman: fungsi-fungsi
ini menolak pemanggil anonim, jadi probe tidak menulis apa pun).

## Yang sudah terpasang di production

| Fungsi | Status |
| --- | --- |
| `current_app_user_id()` | ada |
| `current_app_role()` | ada |
| `is_app_staff()` | ada |
| `is_app_super_admin()` | ada |
| `provision_app_user(p_name)` | ada |
| `get_platform_settings()` | ada — **versi lama** (tidak mengembalikan `_revision`) |
| `set_platform_settings(p_settings)` | ada — **versi lama** (tidak men-stamp `_revision`, hanya super admin) |
| `admin_update_kost_status(p_kost_id, p_status)` | ada |
| `admin_moderate_user(...)` | ada |
| `submit_app_review(...)` | ada |
| `review_kost_report(...)` | ada |
| `review_owner_verification_application(...)` | ada |
| `owner_favorite_count_for_current_app_user()` | ada |
| `resubmit_kost_for_current_app_user(...)` | ada |
| `update_my_kost_status_for_current_app_user(...)` | ada |

## Yang BELUM terpasang

| Fungsi | Dampak |
| --- | --- |
| `ensure_platform_settings_revision()` | Revisi CMS selalu `0`, guard dedupe landing page tidak aktif, revisi tidak durable/monoton lintas instance Vercel |
| `admin_delete_kosts(p_kost_ids, p_reason)` | **Hapus massal kost gagal** untuk kost yang punya percakapan/pesan (RLS menolak admin menghapus baris milik pengguna lain) |
| `admin_delete_kost(p_kost_id, p_reason)` | Hapus satuan kost gagal untuk kasus yang sama |

## Yang harus dijalankan operator

### 1. `supabase_landing_settings_revision.sql` — WAJIB

Isi:
- `set_platform_settings(p_settings)` — **tetap menuntut super admin**
  (role `developer`) seperti sekarang, tetapi sekarang juga men-stamp
  `_revision` dari sequence `landing_settings_rev_seq`.
- `ensure_platform_settings_revision()` — men-backfill revisi untuk dokumen
  lama yang belum punya `_revision`.
- `get_platform_settings()` — selalu mengembalikan `_revision` dan
  `_updated_at` (fallback ke kolom `updated_at` baris).

> **Catatan permission:** versi `supabase_landing_settings_persistence.sql`
> yang ada di repo mengizinkan **semua staf** (developer/admin/moderator)
> menulis settings, sedangkan fungsi yang terdeploy hanya mengizinkan
> **super admin**. Berkas `supabase_landing_settings_revision.sql` sengaja
> **mempertahankan** aturan super admin. Pakai berkas repo bila kamu memang
> ingin staf biasa bisa mengedit konten Landing Page.

Verifikasi:
```sql
SELECT to_regprocedure('public.ensure_platform_settings_revision()') IS NOT NULL;  -- true
```

### 2. `supabase_admin_kost_delete.sql` — WAJIB

Isi: `admin_delete_kosts(bigint[], text)` dan `admin_delete_kost(bigint, text)`
— `SECURITY DEFINER`, memverifikasi actor lewat identity bridge, menghapus
pesan → chat → semua tabel anak (daftar diambil dari katalog foreign key) →
kost, menulis audit `activity_logs`, dan mengembalikan jumlah baris yang
benar-benar terhapus.

Sudah tercakup juga di `supabase_all_migrations_fastapi.sql` (section
`20261025_admin_kost_delete.sql`).

Verifikasi:
```sql
SELECT to_regprocedure('public.admin_delete_kosts(bigint[], text)') IS NOT NULL;  -- true
```

### 3. `supabase_landing_realtime.sql` — OPSIONAL

Menambahkan `platform_settings`, `advertisements`, dan `application_releases` ke
publikasi `supabase_realtime` + policy baca publik. Tanpa ini, channel Broadcast
tetap bekerja (itu jalur utama), tetapi `postgres_changes` tidak.

## Cara menjalankan

Supabase Dashboard → project **Project A** (`gtnsmljlztypqefhojjn`) →
**SQL Editor** → New query → paste isi file → **Run**. Ketiganya idempotent
(`CREATE OR REPLACE` + guard), jadi aman dijalankan berulang kali.

Setelah migration diterapkan, backend tidak perlu di-deploy ulang: FastAPI
sudah otomatis memakai RPC bila tersedia dan jatuh ke jalur manual bila belum
(responsnya melaporkan lewat `mode: "rpc"` atau `mode: "fallback"`).
