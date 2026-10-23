# Verifikasi Pemilik Berbasis Properti

Status: berlaku sejak Oktober 2026. Perubahan ini masuk ke rilis Android
berikutnya setelah v1.1.2.

## Prinsip

Verifikasi pemilik **tidak meminta KTP, NIK, selfie identitas, atau surat
kuasa pribadi**. Yang dibuktikan adalah bahwa pengaju benar-benar mengelola
properti yang didaftarkan, bukan identitas kependudukannya.

Bukti yang dikumpulkan:

| Bukti | Wajib | Fungsi |
| --- | --- | --- |
| Nama properti dan alamat | Ya | Menghubungkan pengajuan dengan properti nyata |
| Nomor WhatsApp aktif | Ya | Kontak verifikasi dan tindak lanjut |
| Foto tampak depan properti | Ya | Memperlihatkan bangunan, nama, atau nomor kost |
| Foto kode verifikasi di lokasi | Ya | Membuktikan pengaju berada di properti saat mengajukan |
| Foto kamar / area umum | Disarankan | Memastikan properti benar-benar kamar kost |

Foto disimpan di bucket privat `verification-docs`. Pemilik dan staf membukanya
lewat URL bertanda tangan yang berlaku 10 menit.

## Alur

1. Pemilik membuka **Profil → Ajukan Pemilik**.
2. Aplikasi membuat kode acak `CKK-XXXX` (contoh `CKK-7F3A`) untuk sesi dialog.
3. Pemilik menulis kode itu di kertas, meletakkannya di depan properti, lalu
   memotret:
   - tampak depan properti;
   - kertas kode verifikasi;
   - kamar atau area umum (opsional).
4. Ketiga foto diunggah ke bucket privat. Nama file tidak memuat data pribadi.
5. Catatan pengajuan diawali penanda:

   ```text
   [verifikasi-properti] Kode: CKK-7F3A | Nama Kost: ... | Alamat: ... | WA: ...
   ```

6. Admin meninjau bukti. Aplikasi admin Android menampilkan tiga URL bertanda
   tangan; dashboard web menampilkan catatan dan antrean yang sama.
7. Admin memilih **Setujui**, **Minta revisi**, atau **Tolak** dengan alasan
   yang mengacu pada kualitas bukti properti, bukan identitas pribadi.

## Kolom database lama

Tidak ada migrasi baru yang diperlukan untuk rilis ini. Tiga kolom lama di
`public.users` dipakai ulang dengan makna baru:

| Kolom lama | Isi baru |
| --- | --- |
| `ktp_path` | Foto tampak depan properti |
| `selfie_path` | Foto kode verifikasi di lokasi |
| `kepemilikan_path` | Foto kamar / area umum |

Nama kolom dipertahankan agar APK lama yang masih beredar tidak langsung rusak
dan agar RPC `submit_owner_verification_application` tidak perlu diubah. RPC
tersebut memang hanya memvalidasi catatan pengajuan, bukan jenis dokumen.

Setelah versi lama tidak lagi dipakai, kolom bisa di-rename lewat migration
tersendiri. Sampai saat itu, jangan menganggap nama kolom sebagai jenis data
yang dikumpulkan.

## Data lama

Pengajuan lama yang masih berisi KTP/selfie tetap dapat ditinjau. Aplikasi admin
Android mendeteksi penanda `[verifikasi-properti]`:

- pengajuan baru → label **Foto properti**, **Foto kode verifikasi**, **Foto kamar**;
- pengajuan lama → label lama tetap ditampilkan agar admin tidak salah menilai.

File KTP lama tidak diminta ulang. Setelah antrean lama selesai, hapus objek
lama dari bucket privat sesuai kebijakan retensi.

## Dashboard

Pendaftaran publik di `Admin-Gue` (`POST /api/public/owners/register`) juga
memakai bukti properti:

- wajib: `name`, `email`, `phone`, `propertyName`, `address`,
  `verificationCode`, `propertyPhoto`;
- opsional: `roomPhoto`, `photo` (foto profil);
- tidak ada lagi `idType`, `idNumber`, `idPhoto`, atau validasi NIK 16 digit.

Halaman **Pemilik** menampilkan nama properti, kode verifikasi, dan bukti
properti. Data KTP lama tidak ditampilkan atau diubah lagi dari dashboard.

## Berkas terkait

- `CariKostKita mobile app/app/src/main/res/layout/dialog_pengajuan_pemilik.xml`
- `CariKostKita mobile app/app/src/main/java/com/carikostkita/ui/main/profile/ProfileFragment.java`
- `CariKostKita mobile app/app/src/main/java/com/carikostkita/data/repository/VerificationRepository.java`
- `CariKostKita mobile app/app/src/main/java/com/carikostkita/ui/admin/AdminMainActivity.java`
- `Admin-Gue/lib/service.js`
- `Admin-Gue/components/views/OwnersView.jsx`
- `Admin-Gue/components/views/OwnerVerificationQueueView.jsx`
- `CariKostKita mobile app/docs/legal/kebijakan-privasi.md`
- `CariKostKita mobile app/docs/legal/data-safety-play-console.md`

## Verifikasi

```bash
pytest tests/test_owner_verification_property.py
```

Uji manual:

1. Buka dialog pengajuan pemilik; pastikan kode `CKK-XXXX` muncul.
2. Unggah foto properti dan foto kode; pastikan tombol ajukan aktif.
3. Kirim pengajuan; periksa catatan di antrean admin berisi penanda dan kode.
4. Pastikan tidak ada field KTP/NIK/selfie identitas di dialog maupun dashboard.
