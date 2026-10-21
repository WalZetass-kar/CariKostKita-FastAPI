# Real-Time Synchronization — Audit Matrix & Implementation Report

Tanggal: 21 Oktober 2026 (revisi: sumber kebenaran tunggal + realtime aktif)
Stack: Next.js (Landing Page + Admin-Gue) · FastAPI (Vercel) · Supabase (DB + Realtime)

Kriteria keberhasilan: perubahan yang sudah berhasil disimpan via Dashboard Admin
terlihat otomatis pada sesi Landing Page yang sedang terbuka — tanpa reload manual.

## 0. Ringkasan perubahan 21 Oktober 2026

Audit menemukan (dan memperbaiki) enam cacat pada jalur ini:

| # | Temuan | Perbaikan |
|---|--------|-----------|
| 1 | `db.json` lokal mengalahkan FastAPI/Supabase di 3 titik merge → **edit admin berikutnya hilang** | Database menjadi satu-satunya sumber kebenaran; mirror hanya mengisi kekosongan |
| 2 | `NEXT_PUBLIC_SUPABASE_*` tidak pernah diisi → **realtime mati**, hanya polling 30 detik | Kredensial `anon` diambil saat runtime dari `GET /api/v1/public/settings/realtime` (hanya dilayani bila role JWT = `anon`) |
| 3 | `revision` selalu `0` → guard dedupe mati, dan counter per-instance bisa bentrok | Revisi hanya pernah diambil dari sequence database; `ensure_platform_settings_revision()` men-backfill revisi yang hilang |
| 4 | FastAPI menolak penyimpanan tetapi dashboard tetap melaporkan "tersimpan" | Penyimpanan yang gagal → `503 SETTINGS_PERSISTENCE_UNAVAILABLE`; dashboard menampilkan error |
| 5 | Iklan dari dashboard tidak pernah sampai ke landing (proxy selalu return array kosong FastAPI) | Proxy fallback ke Admin-Gue saat FastAPI tidak punya baris |
| 6 | SSR/SEO selalu memakai default CMS | `generateMetadata()` + server component membaca CMS; isi HTML pertama sudah benar |

## 1. Mekanisme yang diterapkan

```
Admin browser --PATCH--> Admin-Gue BFF --PATCH--> FastAPI --RPC--> Supabase (durable)
     |                                                              set_platform_settings
     |                                                              (sequence -> _revision)
     |<-- 200 {revision, updated_at, changed_keys, persistence} -----|
     |--Broadcast settings_updated{revision, updated_at, changed_keys}--> Supabase Realtime
     |                                                                               |
Landing browser <--subscribed (landing-settings + postgres_changes) ---------------|
     |--GET /api/settings (no-store)--> FastAPI (DB-confirmed state)
     |--resolveSettings(...)-------> setAppConfig selektif, tanpa reload
```

- **Primer**: Supabase Realtime Broadcast `landing-settings`/`settings_updated`
  (dipublish admin HANYA setelah FastAPI 200 + konfirmasi durable) +
  `postgres_changes` untuk `platform_settings`, `advertisements`,
  `application_releases` (migrasi `supabase_landing_realtime.sql`).
- **Kredensial**: `NEXT_PUBLIC_SUPABASE_*` bila tersedia; jika tidak, diambil
  runtime dari `GET /api/v1/public/settings/realtime`. Backend **hanya**
  menerbitkan key yang role JWT-nya persis `anon` — key `service_role` tidak
  pernah keluar dari server.
- **Fallback** (hanya saat Realtime tidak SUBSCRIBED): version check ringan
  `GET /api/v1/public/settings/version` tiap 10 detik, refetch penuh hanya
  bila revisi bergerak; bila revisi belum tersedia, refetch penuh tiap 30
  detik. Plus refetch saat tab visible/focus.
- **Revision guard**: `appliedRevisionRef` — event duplikat / out-of-order
  diabaikan; state hanya maju (`revision` monoton dari sequence database).
- **Content guard**: `appliedContentRef` — signature konten dari payload hasil
  `resolveSettings`. Inilah guard yang sesungguhnya: bekerja walaupun revisi
  belum tersedia, dan mencegah re-render yang tidak perlu.
- **Mutasi tetap via FastAPI** dengan auth + otorisasi admin existing.
  Browser tidak pernah memegang service-role key (hanya anon key opsional).
- **Gagal durabel = gagal**: `PATCH /api/v1/admin/settings` mengembalikan
  `503 SETTINGS_PERSISTENCE_UNAVAILABLE` bila RPC penyimpanan tidak berhasil.
  Tidak ada lagi fallback `users.bio` (yang menimpa seluruh baris `developer`
  dan selalu kehilangan edit pada cold start).

## 2. Audit matrix

| # | Elemen | Sumber data | Endpoint baca | Endpoint tulis | Mekanisme sinkron | Cache terkait & penanganan | Hasil tes |
|---|--------|-------------|---------------|----------------|-------------------|----------------------------|-----------|
| 1 | Nama app, tagline, kota | FastAPI settings | `GET /api/v1/public/settings` | `PATCH /api/v1/admin/settings` | Broadcast + refetch → `setAppConfig` | `no-store` + ETag `W/"landing-settings-N"`; Next proxy `no-store` | E2E ✔ otomatis |
| 2 | Logo navbar | settings `logo_url` | sama | sama | Broadcast + refetch; `withRevision(url, rev)` bust cache; `logoFailed` di-reset saat URL berubah | Browser image cache di-bust via `?v=N`; data-URL diabaikan | E2E ✔ |
| 3 | Logo footer | settings `footer_logo_url` (fallback `logo_url`) | sama | sama | sama seperti logo navbar | sama | E2E ✔ |
| 4 | Favicon | settings `favicon_url` → `<link rel=icon>` | sama | sama | Broadcast + refetch; href di-update + `?v=N` | **Batasan browser**: favicon di-cache agresif per origin; tab yang sudah terbuka bisa tetap menampilkan ikon lama sampai hard-refresh. Ini batasan browser, bukan bug sinkronisasi. | E2E ✔ (href ter-update); visual tab lama tergantung browser |
| 5 | App icon / apple-touch-icon | settings `app_icon_url` | sama | sama | sama seperti favicon | sama seperti favicon | E2E ✔ |
| 6 | OG image / SEO (title, desc, keywords) | settings `site_*`, `meta_keywords`, `og_image_url` | sama | sama | Broadcast + refetch; `document.title`/meta di-update via effect | `generateMetadata()` membaca CMS di server (revalidate 60s), jadi HTML pertama dan tag SEO sudah benar; `layout.tsx` tidak lagi memakai metadata statis | E2E ✔ |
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
- **Revisi 21 Oktober 2026**:
  - Fallback `users.bio` **dihapus** dari kedua sisi (baca dan tulis). Ia
    menimpa kolom `bio` seluruh baris `role = 'developer'` dan tidak pernah bisa
    membawa revisi yang durable.
  - `PATCH /api/v1/admin/settings` kini **fail-loud**: bila RPC penyimpanan
    gagal, respons `503 SETTINGS_PERSISTENCE_UNAVAILABLE` dan instance tidak
    menyajikan konten yang belum tersimpan. Tidak ada lagi "sukses" palsu.
  - `GET /api/v1/admin/settings` **fail-loud** dengan `503
    SETTINGS_STORE_UNAVAILABLE` bila store tidak terjangkau, supaya dashboard
    tidak menampilkan default seolah-olah CMS kosong.
  - Payload publik kini membawa `settings_source` (`database` / `memory` /
    `unavailable` / `defaults`) sehingga "CMS kosong" dapat dibedakan dari
    "CMS tidak terhubung".
  - `get_platform_settings()` selalu menyertakan `_revision` dan
    `_updated_at` (fallback ke kolom `updated_at` baris), dan fungsi baru
    `ensure_platform_settings_revision()` men-backfill revisi sequence untuk
    dokumen lama. Membuka Dashboard Admin sekali sudah cukup untuk memulihkan
    revisi.
  - Admin-Gue hanya mengirim **field yang berubah** (diff terhadap baseline
    terverifikasi), sehingga satu penyimpanan tidak pernah menimpa field lain.
  - Admin-Gue menampilkan error backend apa adanya; sebelumnya error FastAPI
    ditelan dan UI tetap menampilkan "tersimpan".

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
6. Periksa revisi: `SELECT value->>'_revision' FROM public.platform_settings
   WHERE key = 'landing_settings';` → harus angka. Bila kosong, jalankan
   `SELECT public.ensure_platform_settings_revision();` (butuh role
   `authenticated`), atau cukup buka Dashboard Admin sekali.
7. Rollback bila perlu:
   `DROP FUNCTION IF EXISTS public.set_platform_settings(jsonb);`
   `DROP FUNCTION IF EXISTS public.get_platform_settings();`
   `DROP FUNCTION IF EXISTS public.ensure_platform_settings_revision();`
   (tabel/sequence dibiarkan; API berhenti dengan `503` yang jelas alih-alih
   Diam-diam menyimpan perubahan di memori).

**Tes**: `tests/test_realtime_settings.py`
(`test_patch_adopts_database_minted_revision`,
`test_cold_instance_converges_to_stored_revision`,
`test_patch_fails_loudly_when_the_durable_store_is_unavailable`,
`test_admin_read_fails_loudly_when_the_durable_store_is_unavailable`),
`tests/test_landing_settings_contract.py` (kredensial realtime hanya untuk
key `anon`), `tests/test_realtime_e2e_simulation.py`,
`tests/test_migration_sql_audit.py` (guard regresi 42703 untuk kedua file SQL).

## 4. Aturan merge (sumber kebenaran tunggal)

Seluruh jalur baca memakai urutan yang sama: **paling otoritatif menang**.

| Lapis | Sumber | Peran |
|---|---|---|
| 1 | `defaults` | Nilai bawaan kode, hanya untuk field yang tidak ada di mana pun |
| 2 | `Admin-Gue/data/db.json` (file lokal) | Cermin lokal, opsional, hanya untuk pengembangan |
| 3 | `Admin-Gue` `/api/public/settings` | Cermin HTTP, isi database + cermin lokal |
| 4 | FastAPI `/api/v1/public/settings` | **Otoritatif** — isi durable dari Supabase |

Aturan tambahan:

- `Landing Page/app/api/settings/route.ts` menerapkan
  `applyAuthoritativeAliases(...)`: setiap nilai `snake_case` dari payload
  otoritatif juga ditulis ulang ke alias `camelCase`-nya. Tanpa itu, salinan
  `camelCase` yang basi dari cermin bisa menang di normalisasi.
- `Admin-Gue/app/api/public/[...slug]/route.js` dan
  `Admin-Gue/app/api/admin/[...slug]/route.js` memakai
  `{ ...localSystem, ...remoteSettings }` — cermin lokal hanya mengisi
  kekosongan, tidak pernah menimpa nilai yang sudah dikonfirmasi database.
- Path absolut mesin pengembang tidak lagi ada di repo. Pemacaan cermin
  lokal hanya aktif bila `ADMIN_GUE_LOCAL_DB_PATH` disetel eksplisit, dan
  tidak pernah terjadi di production.
- Alias `camelCase`/`snake_case` selalu dibuat berdampingan oleh FastAPI,
  sehingga kedua gaya nama selalu berisi nilai yang sama.

## 5. Iklan dan aset

`GET /api/v1/public/settings/ads` bersifat read-only dan hanya membaca tabel
`advertisements` di Supabase. `Landing Page/app/api/ads/route.ts` memakai
FastAPI lebih dulu dan **fallback ke Admin-Gue bila hasilnya kosong**;
sebelumnya array kosong langsung dikembalikan sehingga iklan yang dibuat di
dashboard tidak pernah tampil.

Belum ada endpoint mutasi iklan di FastAPI: operasi iklan Admin-Gue masih
meneruskan ke gateway Laravel lama. parity itu tetap menjadi gap migrasi.
