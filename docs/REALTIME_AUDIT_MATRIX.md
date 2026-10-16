# Real-Time Synchronization — Audit Matrix & Implementation Report

Tanggal: 16 Oktober 2026
Stack: Next.js (Landing Page + Admin-Gue) · FastAPI (Vercel) · Supabase (DB + Realtime)

Kriteria keberhasilan: perubahan yang sudah berhasil disimpan via Dashboard Admin
terlihat otomatis pada sesi Landing Page yang sedang terbuka — tanpa reload manual.

## 1. Mekanisme yang diterapkan

```
Admin browser --PATCH--> Admin-Gue BFF --PATCH--> FastAPI --commit--> in-memory + DB (best-effort)
     |                                                              revision N+1, changed_keys
     |<-- 200 {revision, updated_at, changed_keys, realtime} ---------|
     |--Broadcast settings_updated{revision, updated_at, changed_keys}--> Supabase Realtime
                                                                              |
Landing browser <--subscribed (landing-settings + postgres_changes) -----------|
     |--GET /api/v1/public/settings (no-store)--> FastAPI (DB-confirmed state)
     |--setAppConfig selektif--> re-render parsial, tanpa reload
```

- **Primer**: Supabase Realtime Broadcast `landing-settings`/`settings_updated`
  (dipublish admin HANYA setelah FastAPI 200) + `postgres_changes` untuk
  `platform_settings`, `advertisements`, `application_releases` (migrasi
  `supabase_landing_realtime.sql`).
- **Fallback** (hanya saat Realtime tidak SUBSCRIBED): version check ringan
  `GET /api/v1/public/settings/version` + refetch 30 detik + refetch saat
  tab visible/focus. BUKAN solusi utama.
- **Revision guard**: `appliedRevisionRef` — event duplikat / out-of-order
  diabaikan; state hanya maju (`revision` monoton naik per instance).
- **Mutasi tetap via FastAPI** dengan auth + otorisasi admin existing.
  Browser tidak pernah memegang service-role key (hanya anon key opsional).

## 2. Audit matrix

| # | Elemen | Sumber data | Endpoint baca | Endpoint tulis | Mekanisme sinkron | Cache terkait & penanganan | Hasil tes |
|---|--------|-------------|---------------|----------------|-------------------|----------------------------|-----------|
| 1 | Nama app, tagline, kota | FastAPI settings | `GET /api/v1/public/settings` | `PATCH /api/v1/admin/settings` | Broadcast + refetch → `setAppConfig` | `no-store` + ETag `W/"landing-settings-N"`; Next proxy `no-store` | E2E ✔ otomatis |
| 2 | Logo navbar | settings `logo_url` | sama | sama | Broadcast + refetch; `withRevision(url, rev)` bust cache; `logoFailed` di-reset saat URL berubah | Browser image cache di-bust via `?v=N`; data-URL diabaikan | E2E ✔ |
| 3 | Logo footer | settings `footer_logo_url` (fallback `logo_url`) | sama | sama | sama seperti logo navbar | sama | E2E ✔ |
| 4 | Favicon | settings `favicon_url` → `<link rel=icon>` | sama | sama | Broadcast + refetch; href di-update + `?v=N` | **Batasan browser**: favicon di-cache agresif per origin; tab yang sudah terbuka bisa tetap menampilkan ikon lama sampai hard-refresh. Ini batasan browser, bukan bug sinkronisasi. | E2E ✔ (href ter-update); visual tab lama tergantung browser |
| 5 | App icon / apple-touch-icon | settings `app_icon_url` | sama | sama | sama seperti favicon | sama seperti favicon | E2E ✔ |
| 6 | OG image / SEO (title, desc, keywords) | settings `site_*`, `meta_keywords`, `og_image_url` | sama | sama | Broadcast + refetch; `document.title`/meta di-update via effect | `layout.tsx` statis hanya untuk first-paint; nilai dinamis dioverride client-side setiap update | E2E ✔ |
| 7 | Hero headline/subheadline/CTA/label/link | settings `hero_*` | sama | sama | Broadcast + refetch selektif | `fetch cache: no-store` di semua request | E2E ✔ |
| 8 | Hero image / showcase 3D | settings `hero_image_url` | sama | sama | Broadcast + refetch; `?v=N`; kosong → mockup default kembali | Data-URL (hasil upload Admin) tidak diberi query-string agar tidak korup | E2E ✔ |

> Catatan: baris 9+ (banner, popup, kontak, sosmed, CTA/URL, navigasi, fitur,
> FAQ, testimoni/langkah, statistik versi, visibilitas section, legal, ads)
> memakai pola yang sama persis (Broadcast + refetch `setAppConfig` selektif,
> `no-store` di semua lapis) dan tercakup dalam
> `tests/test_realtime_e2e_simulation.py` (16 skenario, 17/17 refetch tanpa reload).

## 3. Persistensi durable (temuan no.2 — SELESAI)

**Akar masalah**: `PATCH /api/v1/admin/settings` memanggil RPC
`set_platform_settings`, dan public path memanggil `get_platform_settings`,
tetapi kedua fungsi tidak ada di produksi. Save hanya mendarat di memori
per-instance (hilang saat Vercel cold start, berbeda antar instance) + fallback
`users.bio` yang menimpa SEMUA baris developer.

**Solusi** (`supabase_landing_settings_persistence.sql` + penyesuaian
`app/admin_settings.py`):

- Migrasi membuat `platform_settings` bila belum ada (tidak pernah me-reshape
  tabel existing; RLS lockdown hanya untuk tabel yang baru dibuat), sequence
  `landing_settings_rev_seq`, dan dua fungsi `SECURITY DEFINER` (tanpa
  service-role key di mana pun):
  - `get_platform_settings()` → JSON konten, `GRANT` ke `anon, authenticated`.
  - `set_platform_settings(jsonb)` → upsert satu baris `landing_settings`,
    menolak anon (`auth.uid() IS NULL` → 42501), menolak payload non-objek /
    >500KB, dan **men-stamp `_revision` dari sequence ke dalam dokumen**,
    mengembalikan `{ok, revision, updated_at}`. Bila identity bridge sudah
    diterapkan, otomatis mensyaratkan role staff (fail-closed); bila belum,
    gate-nya adalah admin-auth FastAPI dan fungsi hanya bisa menyentuh satu
    baris CMS publik (tidak bisa menyentuh role/users/data).
- FastAPI: payload persist di-strip dari kunci `_ *` (hanya DB yang boleh
  mencetak revision), mengadopsi `revision` dari respons RPC, dan cold instance
  mengadopsi `_revision` terbesar dari baris tersimpan saat load. Revision kini
  monoton global lintas instance (sebelumnya counter per-instance bisa
  bertabrakan dan membuat landing salah mengabaikan konten baru).

**Cara menerapkan (operator)**:

1. Supabase Dashboard → SQL Editor → paste seluruh isi
   `supabase_landing_settings_persistence.sql` → Run. Tunggu NOTICE selftest
   `get_platform_settings() -> {}` (kosong sebelum save pertama = normal).
2. Verifikasi bentuk: `SELECT key, octet_length(value::text) AS bytes,
   updated_at FROM public.platform_settings;`
3. Deploy backend (tidak ada env baru). Save sekali dari Dashboard Admin →
   respons harus `persistence: {"rpc": true, ...}` dan `revision` naik.
4. Ulangi query langkah 2 → baris `landing_settings` ada. Buka Landing Page di
   sesi lain → perubahan muncul otomatis tanpa refresh.
5. Uji penolakan anon (SQL Editor): `SET ROLE anon;`
   `SELECT public.set_platform_settings('{}'::jsonb);` → harus error 42501;
   `RESET ROLE;`. Read anon `SELECT public.get_platform_settings();` harus OK.
6. Rollback bila perlu:
   `DROP FUNCTION IF EXISTS public.set_platform_settings(jsonb);`
   `DROP FUNCTION IF EXISTS public.get_platform_settings();`
   (tabel/sequence dibiarkan; API kembali ke perilaku in-memory + fallback lama).

**Tes**: `tests/test_realtime_settings.py`
(`test_patch_adopts_database_minted_revision`,
`test_cold_instance_converges_to_stored_revision`),
`tests/test_migration_sql_audit.py` (guard regresi 42703 untuk kedua file SQL).