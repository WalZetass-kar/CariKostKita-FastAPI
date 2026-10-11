# Arsitektur

``` text
Android Java ───────┐
Landing Next.js ────┼── HTTPS REST ──> FastAPI on Vercel
Admin Next.js ──────┘                       │
                                           ├── Supabase A: database utama
                                           └── Supabase B: Storage
```

## Prinsip

-   FastAPI menangani validasi, aturan bisnis, otorisasi, dan kontrak
    REST.
-   Gunakan Supabase Python SDK/Data API melalui HTTPS untuk operasi
    yang didukung. Jangan bergantung pada koneksi PostgreSQL langsung
    port 5432 untuk solusi ini.
-   Project A dan B punya URL, key, policy, dan konfigurasi terpisah.
-   Token Auth Project A tidak otomatis sah untuk Storage Project B.
-   Untuk file besar, pertimbangkan signed upload URL agar file dikirim
    langsung ke Storage, bukan diproxy melalui Vercel Function.
-   Realtime chat sebaiknya mengevaluasi Supabase Realtime atau layanan
    khusus; jangan menahan request HTTP untuk meniru koneksi permanen.

## Autentikasi

Audit dahulu apakah login memakai Supabase Auth Project A. Jika ya,
klien mengirim access token dan API harus memverifikasi token dengan
cara resmi; jangan hanya decode JWT. Role dan ownership harus diperiksa
dari sumber tepercaya.

## Environment variables

``` dotenv
SUPABASE_DB_URL=
SUPABASE_DB_KEY=
SUPABASE_STORAGE_URL=
SUPABASE_STORAGE_KEY=
```

Gunakan key berhak minimum yang cocok dengan operasi dan RLS. Jika ada
secret admin/server-side, simpan terpisah di Vercel dan jangan pernah
kirim ke klien.

## Konvensi

-   Prefix endpoint: `/api/v1`.
-   JSON dan status HTTP yang sesuai.
-   Pagination dan select kolom eksplisit.
-   Jangan menyediakan endpoint generik untuk membaca tabel/kolom
    arbitrer.
-   Jangan cache data privat lintas pengguna.
