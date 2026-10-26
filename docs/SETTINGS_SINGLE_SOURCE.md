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
  0. pindahkan gambar Base64 lama ke Vercel Blob (bila ada)
  1. teruskan ke FastAPI PATCH /api/v1/admin/settings   (durable, wajib berhasil)
  2. bila berhasil, tulis mirror data/db.json
  3. gabungkan balasan server ke mirror
```

Langkah 0 berjalan di server Admin, jadi tab Dashboard yang masih memakai
bundle lama tetap bisa menyimpan. Nilai `logoUrl`/`logo_url` dan field gambar
lain yang menunjuk gambar yang sama hanya diunggah sekali, lalu diganti URL
Blob pendek sebelum diteruskan ke FastAPI. Respons menyertakan
`inline_images_migrated` agar Dashboard dapat menampilkan field yang dibersihkan.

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

1. Build APK, lalu pilih salah satu jalur distribusi:
   - unggah ke GitHub Release dengan nama `CariKostKita-v<versi>-release.apk`, atau
   - unggah langsung dari Dashboard Admin (`Settings → Sistem` atau
     `Landing Page → Hero & Banner`). Berkas disimpan di Vercel Blob dan
     `apk_url` otomatis berisi URL publiknya. Batas unggahan dashboard adalah
     4 MB; untuk APK yang lebih besar gunakan GitHub Release.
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
   aset rilis (GitHub atau URL unggahan dashboard), hash aset vs APK lokal,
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
    "version_name": "v1.1.3",
    "version_code": 5,
    "apk_size": "3.3 MB",
    "apk_url": "https://github.com/WalZetass-kar/CariKostKita/releases/download/v1.1.3/CariKostKita-v1.1.3-release.apk",
    "github_url": "https://github.com/WalZetass-kar/CariKostKita",
    "release_notes": "Rilis resmi CariKostKita v1.1.3: verifikasi pemilik berbasis properti tanpa KTP dan beranda 10 kost terdekat."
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

## Unggahan dashboard (Vercel Blob)

Dashboard Admin mengunggah APK dan gambar ke Vercel Blob, bukan ke disk
serverless dan bukan sebagai Base64. `platform_settings` hanya menyimpan URL
pendek hasil unggahan. Ini mencegah error `settings payload too large` yang
dulu diterjemahkan keliru sebagai 503 "apply migration".

- Store: `carikostkita-releases` (public), terhubung ke proyek Admin.
- Token server: `BLOB_READ_WRITE_TOKEN` (hanya Production/Preview/Development
  Vercel; jangan pernah memakai prefix `NEXT_PUBLIC_`).
- Batas request Vercel 4.5 MB; route membatasi APK/gambar 4 MB.
- FastAPI menolak payload settings di atas 480 KB dengan HTTP 413 dan
  `code = SETTINGS_PAYLOAD_TOO_LARGE` sebelum memanggil RPC. RPC tetap punya
  batas keras 500 KB sebagai pertahanan terakhir.
- Jika sebuah nilai lama masih berupa `data:image/...`, Dashboard tidak perlu
  menghapusnya manual. PATCH berikutnya memigrasikannya ke Blob secara
  otomatis. Bila migrasi gagal, Dashboard menampilkan error yang menyebut field
  bermasalah dan tidak mengirim Base64 ke FastAPI.
- Landing Page dirender dinamis (`force-dynamic`, fetch `no-store`). HTML dan
  tag SEO langsung mengikuti revision terbaru, tanpa menunggu jendela ISR 60
  detik. Tab Landing yang sudah terbuka juga memeriksa pointer versi setiap 10
  detik (30 detik saat Realtime aktif) dan refetch saat fokus/visible, walaupun
  Realtime melaporkan `SUBSCRIBED`.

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

### Baris lama (sudah dibersihkan)

Pada 23 Oktober 2026 baris lama dirapikan lewat PostgREST dengan JWT admin:

- `github_repo_url` diubah dari `https://github.com/g-423/KosKita` menjadi
  `https://github.com/WalZetass-kar/CariKostKita`;
- `platform_maintenance_mode` dan `default_city` dihapus karena tidak dibaca
  kode runtime mana pun.

Tabel kini berisi lima baris: `app_name`, `contact_whatsapp`,
`github_repo_url`, `landing_settings`, dan `owner_registration_whatsapp`.
Hanya `landing_settings` yang dibaca Landing/FastAPI untuk konten rilis;
baris lain adalah metadata lama yang tidak memengaruhi halaman.

Jangan menghapus baris `landing_settings`; itulah satu-satunya baris yang
menentukan isi halaman. `set_platform_settings` tetap hanya menulis baris itu.

## Kenapa dulu rusak

1. `platform_settings` menyimpan `v1.1.1` / `v1.0.1` / tautan repo lama.
2. Mirror dashboard menyimpan nilai serupa.
3. Default kode sudah diperbaiki, tetapi **nilai durable menang** atas default,
   sehingga halaman tetap menampilkan versi lama dan tombol unduh 404.

Kesimpulan: memperbaiki kode saja tidak cukup; store durable harus ikut
diperbarui, dan mirror tidak boleh dipercaya sebagai sumber kebenaran.
