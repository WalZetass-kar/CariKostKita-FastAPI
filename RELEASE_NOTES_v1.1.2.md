## CariKostKita v1.1.2

Rilis resmi APK Android CariKostKita.

### Yang baru

- **Beranda lebih ringan**: 10 kost terdekat ditampilkan lebih dulu, sisanya
  dimuat bertahap saat digulir (+10 per halaman). Judul bagian menampilkan
  "N dari M".
- **Pengaturan satu sumber**: seluruh nilai rilis dibaca dari
  `platform_settings`; dashboard kini ikut mengirim `versionCode`.
- **Unduhan APK lebih aman**: route `/releases/[filename]` hanya melayani nama
  berkas yang persis ada; bila tidak ada, redirect ke rilis resmi. Tidak ada
  lagi biner versi lain yang disajikan dengan nama versi baru.
- **Sinkronisasi rilis**: seed dashboard, default Landing Page, dan FastAPI
  semuanya v1.1.2 / versionCode 4.

### Berkas

- `CariKostKita-v1.1.2-release.apk`
- Ukuran: 3.3 MB (3.502.505 byte)
- SHA-256: `ae49f760f603f8a9138e8339a55b7825ff5a164e7b045135ea9cd68905bbc555`
- Minimal Android 8.0+

### Catatan

Rilis ini melengkapi tautan v1.1.2 yang sebelumnya belum tersedia di GitHub
Release, sehingga tombol unduh di Landing Page sempat mengarah ke 404.
