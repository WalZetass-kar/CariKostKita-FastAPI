# Acceptance Tests

Gunakan `PASS`, `FAIL`, atau `NOT RUN`; jangan klaim lulus tanpa hasil.

## Deployment

-   [ ] Vercel deployment berhasil.
-   [ ] `/health` merespons tanpa detail internal.
-   [ ] Environment variables ada pada environment yang benar.
-   [ ] Tidak ada secret di Git, log, response, atau bundle frontend.
-   [ ] Preview tidak memakai hak produksi secara tidak sengaja.

## Database A

-   [ ] URL/key berasal dari Project A.
-   [ ] Query read-only berhasil melalui SDK/Data API.
-   [ ] Nama tabel/kolom cocok dengan schema.
-   [ ] RLS dan policies diuji.
-   [ ] Permission error tidak membocorkan detail internal.
-   [ ] Pagination dan limit bekerja.
-   [ ] Tidak ada dummy data pada produksi.

## Auth dan role

-   [ ] Endpoint privat menolak request tanpa token.
-   [ ] Token invalid/expired ditolak.
-   [ ] Pencari tidak bisa mengakses endpoint pemilik/admin.
-   [ ] Pemilik A tidak dapat mengubah listing pemilik B.
-   [ ] Pengguna tidak dapat menaikkan role sendiri menjadi admin.
-   [ ] Endpoint admin menolak non-admin.

## Storage B

-   [ ] URL/key berasal dari Project B.
-   [ ] Bucket dan policy sesuai.
-   [ ] Format dan ukuran file divalidasi.
-   [ ] File privat tidak dapat diakses anonim.
-   [ ] Token Project A tidak otomatis dianggap sah untuk Project B.
-   [ ] Upload besar tidak diproxy tanpa alasan.

## Klien dan migrasi

-   [ ] Android Java memakai HTTPS API.
-   [ ] Landing page memakai API yang sama.
-   [ ] Dashboard admin memakai autentikasi admin.
-   [ ] Tidak ada secret backend di browser/APK.
-   [ ] Loading, empty, dan error state tertangani.
-   [ ] Endpoint Laravel lama dipetakan.
-   [ ] Regression test lulus.
-   [ ] Rollback tersedia.
-   [ ] Laravel belum dihentikan sebelum semua klien pindah.
