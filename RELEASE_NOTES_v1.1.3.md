## CariKostKita v1.1.3

Rilis resmi Android CariKostKita. APK ini adalah build yang sama dengan yang
diperiksa oleh `scripts/verify_release.py` dan disajikan oleh Landing Page.

### Yang baru

- **Verifikasi pemilik berbasis properti.** Pendaftaran pemilik kini meminta
  foto fasad properti, foto kode verifikasi di lokasi, dan foto kamar/area
  (opsional). Tidak ada lagi permintaan KTP, selfie dengan KTP, atau surat
  kepemilikan pribadi.
- **Beranda lebih ringkas.** Beranda hanya menampilkan 10 kost terdekat dari
  lokasi yang terdeteksi. Tombol **Lihat selengkapnya** membuka daftar lengkap
  di tab Cari; daftar tidak lagi memanjang otomatis saat digulir.
- Perbaikan alur moderasi admin, dokumentasi, dan CI lintas repo.

### Berkas rilis

- Nama: `CariKostKita-v1.1.3-release.apk`
- Versi: **1.1.3** (`versionCode 5`)
- Ukuran: 3.3 MB (**3.502.729 byte**)
- SHA-256:
  `0800206946888640e230bf31ac355190fc30dd47debc6fee6d7258e72342a031`
- Minimum Android: 8.0 (API 24)
- Signing: sertifikat yang sama dengan v1.1.2 agar pembaruan di perangkat
  yang sudah memasang v1.1.2 tetap kompatibel. APK belum ditandatangani
  dengan kunci rilis Play Store.

### Catatan

- Tidak ada permintaan KTP/selfie untuk pendaftaran pemilik pada rilis ini.
- Unduh hanya dari GitHub Release resmi ini atau Landing Page resmi
  CariKostKita.
- Database `platform_settings` dan Landing Page adalah sumber kebenaran untuk
  versi dan tautan unduhan terbaru.
