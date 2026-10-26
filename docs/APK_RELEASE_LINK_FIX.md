# Insiden: Tautan Rilis APK di Landing Page Menunjuk Repo Lama

Tanggal kejadian: 22 Oktober 2026
Dampak: seluruh tombol **Download APK** di landing page produksi rusak (HTTP 404)
Status: **selesai** — kode, CMS, dan guard sudah diperbaiki

## Gejala

Pemeriksaan DOM di `https://www.carikostkita.my.id/` menunjukkan:

| Elemen | Nilai saat itu | Status HTTP |
| --- | --- | --- |
| 5 tombol "Download APK" | `github.com/g-423/KosKita/releases/download/v1.0.0-beta/CariKostKita-v1.0.0-beta.apk` | 404 |
| 2 ikon GitHub di footer | `github.com/g-423/KosKita` | 404 (repo tidak ada) |
| Spec bar versi | `v1.0.1` | — (salah) |
| Spec bar ukuran | `6.9 MB` | — (salah) |

Rilis yang benar adalah
`github.com/WalZetass-kar/CariKostKita/releases/download/v1.1.1/CariKostKita-v1.1.1-release.apk`
(HTTP 200, 3.502.189 byte, `application/vnd.android.package-archive`).

## Akar masalah

Ada **empat** lapis default yang menyimpan alamat repo lama. Perbaikan sebelumnya
hanya menyentuh satu di antaranya:

| Berkas | Peran | Kondisi awal |
| --- | --- | --- |
| `Landing Page/lib/landing-config.ts` | default klien | sudah benar (`v1.1.1`) |
| `Landing Page/app/api/settings/route.ts` | default route CMS | **basi** (`v1.0.1`, `6.9 MB`) |
| `app/admin_settings.py` (`_get_base_defaults`) | default API admin | **basi** (`v1.0.1`, `6.9 MB`, repo lama) |
| `app/config.py` (`public_apk_url`) | default URL unduhan | **basi** (repo lama) |

Route `/api/settings` menggabungkan sumber dengan urutan
`defaults route → mirror lokal → mirror Admin-Gue → FastAPI (authoritative)`.
Nilai `apkUrl` lalu dipetakan ke `appConfig.apk` di
`landing-config.ts` (`apk: full.apkUrl || ... || current.apk`), sehingga **nilai
CMS menimpa default klien yang sudah benar**. Karena CMS menyimpan alamat repo
lama, perbaikan di `landing-config.ts` tidak pernah menang.

Konsekuensinya, versi yang benar hanya tampil bila CMS menyimpan sendiri nilai
tersebut — dan CMS justru menyimpan yang basi.

## Perbaikan

### 1. CMS produksi (nilai authoritative)

Diperbarui lewat `PATCH /api/v1/admin/settings` dengan akun super admin.
Revisi platform settings naik 4 → 5.

| Field | Sebelum | Sesudah |
| --- | --- | --- |
| `apk_url` | repo lama, `v1.0.0-beta` | rilis resmi `v1.1.1` |
| `github_url` | `github.com/g-423/KosKita` | `github.com/WalZetass-kar/CariKostKita` |
| `version_name` | `v1.0.1` | `v1.1.1` |
| `version_code` | `1` | `3` |
| `apk_size` | `6.9 MB` | `3.3 MB` |
| `release_notes` | "rilis beta publik" | "rilis resmi v1.1.1" |

### 2. Default kode

Empat berkas di atas disamakan dengan rilis resmi, termasuk nama berkas
fallback unduhan (`CariKostKita-v1.1.1-release.apk`) dan teks `releaseNotes`
yang tidak lagi menyebut rilis beta.

### 3. Guard otomatis

`tests/test_release_link_defaults.py` memaksa keempat sumber tersebut — beserta
versi yang dideklarasikan `CariKostKita mobile app/app/build.gradle` — untuk
selalu menyebut repo dan versi yang sama. Guard gagal bila:

- ada berkas sumber yang menyebut token repo/rilis mati (`g-423`, `KosKita`, `v1.0.0-beta`);
- `public_apk_url` tidak berasal dari repo resmi;
- `version_name` / `version_code` di default API berbeda dari `build.gradle`;
- `apk`, `versionName`, atau konstanta `repo` di landing berbeda dari sumber lain;
- default route CMS tidak menyebut versi Android terkini atau masih `6.9 MB`.

Catatan: `Settings(_env_file=None)` dipakai agar guard membaca nilai **kode**,
bukan nilai `.env` lokal yang bisa berbeda antar mesin.

### 4. Sisa framing "pra-rilis"

Setelah rilis resmi, dua tempat masih menyebut aplikasi dalam tahap pra-rilis:

- heading section kepercayaan di `landing-client.tsx`
  (`VERSI PRA-RILIS` → `UNDUH RESMI`, judul diarahkan ke alasan mengunduh
  langsung dari situs; isi section tetap);
- jawaban FAQ "Mengapa aplikasi belum ada di Google Play Store?" di CMS
  (diperbarui lewat `PATCH .../admin/settings`, revisi 5 → 6) dan pada
  default `app/admin_settings.py`.

## Verifikasi setelah perbaikan

```
DOM produksi: 5 tombol unduh + 2 ikon GitHub -> rilis resmi       OK
Teks produksi : v1.1.1 / 3.3 MB                                   OK
HEAD APK      : 200, 3502189 byte, application/vnd.android...     OK
API publik    : versionName v1.1.1, apkSize 3.3 MB, revision 5   OK
Gambar rusak  : 0                                                 OK
Overflow      : 0 pada 375 / 430 / 768 / 1280 / 1440             OK
pytest        : 246 lulus                                         OK
```

## Pelajaran

1. **Menambal default klien bukan perbaikan** bila ada route yang menimpanya.
   Urutan merge harus diperiksa sampai ke sumber terakhir.
2. **Nilai CMS yang tersimpan mengalahkan semua default.** Memperbaiki kode tidak
   cukup; data yang sudah tertulis di `platform_settings` harus diperbarui juga.
3. **Versi hidup di banyak tempat** (`build.gradle`, CMS, tiga berkas config).
   Tanpa guard lintas-repo, selisih seperti ini muncul kembali diam-diam.

## Pembaruan v1.1.2 (Oktober 2026)

Rilis v1.1.2 sempat diklaim sudah terbit, tetapi verifikasi independen
menunjukkan hal lain:

- API GitHub hanya menampilkan v1.1.1, v1.1.0, dan v1.0.0;
- URL aset v1.1.2 menjawab **404**;
- route `/releases/CariKostKita-v1.1.2-release.apk` justru menyajikan APK
  **v1.1.1** (SHA-256 `5513ed94...`) karena fallback ke `CariKostKita.apk`;
- folder `public/releases` masih menyimpan tujuh APK lama (~24 MB).

Perbaikan yang dilakukan:

1. Release `v1.1.2` dibuat ulang dengan aset
   `CariKostKita-v1.1.2-release.apk` (3.502.505 byte, SHA-256
   `ae49f760f603f8a9138e8339a55b7825ff5a164e7b045135ea9cd68905bbc555`).
2. `public/releases` hanya berisi APK versi terkini; semua alias lama dihapus.
3. Route hanya melayani nama berkas yang persis ada. Bila tidak ada, route
   redirect 307 ke rilis resmi, tidak pernah mengganti nama biner versi lain.
4. Upload APK tidak lagi menulis alias `CariKostKita.apk`.
5. `scripts/verify_release.py` (saat insiden ini 23 titik; kini 27 titik)
   memeriksa GitHub Release, ukuran, hash, `aapt2`, FastAPI, Landing API, HTML,
   dan route unduhan.
6. CI `.github/workflows/ci.yml` menjalankan seluruh test + guard lintas-repo;
   job `release-verify` sekarang berjalan otomatis setelah test pada setiap
   push (dengan retry singkat untuk menunggu deploy Vercel) dan tetap bisa
   dipicu manual lewat `workflow_dispatch`.

Status akhir: **23/23 pemeriksaan lulus** dan seluruh repo sinkron.

## Pembaruan v1.1.3 (Oktober 2026)

Rilis v1.1.3 membawa verifikasi pemilik berbasis properti dan beranda yang
hanya menampilkan 10 kost terdekat. Aset resmi:

- `CariKostKita-v1.1.3-release.apk` (3.502.729 byte, SHA-256
  `0800206946888640e230bf31ac355190fc30dd47debc6fee6d7258e72342a031`).
- Tag `v1.1.3`, `versionCode 5`, `versionName 1.1.3`.
- APK ditandatangani dengan sertifikat yang sama seperti v1.1.2 agar
  pembaruan di perangkat yang sudah memasang v1.1.2 tetap kompatibel.
- `Landing Page/public/releases` hanya berisi APK v1.1.3; APK v1.1.2 dihapus.
- Dashboard Admin dapat mengunggah APK ke Vercel Blob (maksimal 4 MB) dan
  menyimpan URL publiknya di `apk_url`; URL GitHub Release tetap didukung.
- Gerbang rilis: `python scripts/verify_release.py` harus lulus 27/27
  setelah baris `landing_settings` di Supabase diperbarui ke v1.1.3.
