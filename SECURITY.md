# Security Checklist

## Secret

-   Jangan commit `.env`.
-   Jangan masukkan service-role/secret key ke Android, browser, GitHub,
    atau dokumentasi.
-   Rotasi kredensial yang pernah terpapar.
-   Simpan environment variables di Vercel Settings.
-   Jangan mencetak token atau nilai environment ke log.

## RLS dan akses

-   Audit RLS untuk setiap tabel.
-   Jangan menonaktifkan RLS untuk debugging.
-   Uji anonymous, token invalid/expired, pencari, pemilik, admin, dan
    akses lintas pemilik.
-   Role tidak boleh dipercaya dari request body.
-   Pemilik hanya dapat mengubah resource miliknya.
-   Admin harus diverifikasi dari sumber tepercaya.

## Dua project Supabase

-   Database A dan Storage B menggunakan URL/key/policy masing-masing.
-   Token Auth Project A tidak otomatis berlaku pada Project B.
-   Untuk upload lintas project, pilih signed URL/backend-authorized
    flow atau mekanisme autentikasi yang eksplisit.
-   Jangan menjadikan bucket privat publik hanya untuk menghilangkan
    error.

## API

-   Validasi payload, ID, enum, MIME type, dan ukuran file.
-   Gunakan pagination dan limit.
-   Jangan membuat endpoint baca/tulis tabel arbitrer.
-   CORS bukan pengganti autentikasi.
-   Jangan log Authorization header atau signed URL penuh.
-   Tambahkan rate limiting/WAF jika tersedia dan diperlukan.

## Release

-   Pisahkan environment Preview dan Production.
-   Lindungi preview yang mengakses data produksi.
-   Pertahankan rollback plan selama migrasi.
