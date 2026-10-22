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
