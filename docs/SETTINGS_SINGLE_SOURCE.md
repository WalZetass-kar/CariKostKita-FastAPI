# Sumber Tunggal Pengaturan (Settings)

Dokumen ini mengunci aturan main pengaturan Landing Page supaya kejadian
seperti rilis yang "mundur" tidak terulang.

## Ringkas

| Lapisan | Peran | Durasi hidup |
| --- | --- | --- |
| `platform_settings` (Supabase) | **Sumber kebenaran** | Permanen |
| FastAPI `GET /api/v1/public/settings` | Membaca store + default kode | Selama runtime |
| Admin-Gue `data/db.json` | **Mirror** dashboard | Sementara (`/tmp` di Vercel) |
| Default kode (Landing/FastAPI) | Jakarta terakhir | Selama deploy |

Aturan penting: **hanya `platform_settings` yang durable.** Mirror dashboard
hilang setiap cold start di Vercel, jadi ia tidak boleh dianggap sumber
kebenaran.

## Alur baca

```
Landing Page GET /api/settings
  defaults (route.ts)
  → mirror lokal Admin-Gue (opt-in, hanya pengembangan)
  → mirror HTTP Admin-Gue /api/public/settings
  → FastAPI /api/v1/public/settings        <-- paling akhir = MENANG
```

Merge di `Landing Page/app/api/settings/route.ts`:

```ts
{ ...defaults, ...adminLocalSettings, ...adminHttpSettings, ...fastApiSettings }
```

## Alur tulis

```
Dashboard Admin-Gue  →  PATCH /api/admin/settings
  1. teruskan ke FastAPI PATCH /api/v1/admin/settings   (durable, wajib berhasil)
  2. bila berhasil, tulis mirror data/db.json
  3. gabungkan balasan server ke mirror
```

Bila FastAPI menolak, dashboard menampilkan error dan **tidak** menulis mirror.
Ini disengaja: lebih baik gagal terang-terangan daripada menyimpan perubahan
yang tidak pernah sampai ke landing page.

FastAPI sendiri menulis lewat RPC:

```
PATCH /api/v1/admin/settings
  → set_platform_settings(jsonb)      (menaikkan revision secara monoton)
GET   /api/v1/public/settings
  → get_platform_settings()           (revision tertinggi menang)
```

## Yang harus disamakan saat merilis versi baru

Urutkan begini agar tidak ada jendela waktu yang menampilkan tautan mati:

1. Build APK, unggah ke GitHub Release dengan nama
   `CariKostKita-v<versi>-release.apk`.
2. `versionCode`/`versionName` di `CariKostKita mobile app/app/build.gradle`.
3. Default kode:
   - `app/config.py` (`public_apk_url`)
   - `app/admin_settings.py` (`_get_base_defaults`)
   - `Landing Page/app/api/settings/route.ts`
   - `Landing Page/lib/landing-config.ts`
   - `Landing Page/app/releases/[filename]/route.ts`
4. Seed dashboard `Admin-Gue/lib/db.js` + placeholder di
   `LandingPageManagerView.jsx` / `SettingsView.jsx` (termasuk
   `versionCode`, ukuran APK, dan teks FAQ).
5. Patch store durable: `PATCH /api/v1/admin/settings` (lihat bawah).
   Di dashboard, jalurnya adalah `PATCH /api/admin/settings/system`
   (bukan `/api/admin/settings`).
6. `pytest tests/test_release_link_defaults.py` harus lulus.
7. `python scripts/verify_release.py` harus lulus semua. Skrip ini memeriksa
   aset GitHub (nama, ukuran, `state=uploaded`), hash aset vs APK lokal,
   `aapt2`, nilai FastAPI, nilai Landing, HTML Landing, dan route unduhan.

Langkah 3, 4, dan 6 dijaga otomatis oleh test; langkah 5 tidak bisa dijaga oleh
test karena berada di database. Langkah 7 adalah gerbang terakhir yang membaca
semua lapisan dari produksi.

## Memperbarui store durable

```bash
# 1) ambil token
curl -s -X POST https://carikostkitafastapi.vercel.app/api/v1/admin/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@carikostkita.id","password":"<rahasia>"}'

# 2) patch
curl -s -X PATCH https://carikostkitafastapi.vercel.app/api/v1/admin/settings \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{
    "version_name": "v1.1.2",
    "version_code": 4,
    "apk_size": "3.3 MB",
    "apk_url": "https://github.com/WalZetass-kar/CariKostKita/releases/download/v1.1.2/CariKostKita-v1.1.2-release.apk",
    "github_url": "https://github.com/WalZetass-kar/CariKostKita",
    "release_notes": "Rilis resmi CariKostKita v1.1.2."
  }'
```

Balasan `{"success":true,...}` berarti tersimpan. `revision` naik, dan Landing
memakai nilai baru pada permintaan berikutnya (tanpa deploy ulang).

## Aset APK di repo

`Landing Page/public/releases/` hanya boleh berisi satu berkas:
`CariKostKita-v<versi>-release.apk` yang persis sama dengan aset di GitHub
Release. Route `/releases/[filename]` hanya melayani nama yang persis ada;
bila tidak ada, ia redirect 307 ke rilis resmi.

Jangan menambah alias seperti `CariKostKita.apk` atau `app-release.apk`.
Dulu alias inilah yang membuat permintaan
`/releases/CariKostKita-v1.1.2-release.apk` dilayani biner v1.1.1 dengan nama
v1.1.2. Aturan ini dijaga oleh
`test_aset_apk_lokal_hanya_versi_terkini` dan
`test_route_unduhan_tidak_memakai_alias_apk`.

## Tabel `app_settings` sudah tidak ada

Verifikasi langsung ke PostgREST (23 Oktober 2026):

```text
GET /rest/v1/platform_settings -> 200, 7 baris
GET /rest/v1/app_settings      -> 404
  {"code":"PGRST205","message":"Could not find the table
   'public.app_settings' in the schema cache"}
```

Jadi tidak ada tabel kedua yang perlu dibersihkan. Yang ada hanya
`platform_settings`, dan baris durable yang dipakai Landing adalah
`key = 'landing_settings'` (JSON). Kode runtime tidak boleh menambah rujukan
ke nama tabel lain; itu dijaga oleh
`test_tidak_ada_penyimpanan_pengaturan_kedua`.

### Baris lama yang tidak terpakai

Tabel `platform_settings` masih menyimpan beberapa baris lama dari awal
proyek:

| key | isi | Dipakai kode? |
| --- | --- | --- |
| `github_repo_url` | `https://github.com/g-423/KosKita` | tidak |
| `platform_maintenance_mode` | `""` (string kosong) | tidak |
| `default_city` | `Pekanbaru` | tidak |

Baris-baris itu **tidak memengaruhi rilis** karena tidak dibaca siapa pun,
tetapi isinya menyesatkan kalau seseorang membuka tabelnya langsung. Kalau
ingin dirapikan, lakukan lewat SQL Editor Supabase (bukan lewat API, karena
`set_platform_settings` hanya menulis baris `landing_settings`):

```sql
UPDATE public.platform_settings
SET value = 'https://github.com/WalZetass-kar/CariKostKita',
    updated_at = now()
WHERE key = 'github_repo_url';

DELETE FROM public.platform_settings
WHERE key IN ('platform_maintenance_mode', 'default_city')
  AND (value IS NULL OR value = '');
```

Jangan menghapus baris `landing_settings`; itulah satu-satunya baris yang
menentukan isi halaman.

## Kenapa dulu rusak

1. `platform_settings` menyimpan `v1.1.1` / `v1.0.1` / tautan repo lama.
2. Mirror dashboard menyimpan nilai serupa.
3. Default kode sudah diperbaiki, tetapi **nilai durable menang** atas default,
   sehingga halaman tetap menampilkan versi lama dan tombol unduh 404.

Kesimpulan: memperbaiki kode saja tidak cukup; store durable harus ikut
diperbarui, dan mirror tidak boleh dipercaya sebagai sumber kebenaran.
