# Deployment Guide

## Prasyarat

-   GitHub dan Vercel.
-   Supabase A untuk database utama.
-   Supabase B untuk Storage.
-   Python/runtime yang didukung Vercel.
-   Akses untuk mengaudit schema, RLS, dan bucket.
-   Tidak perlu membagikan password/key kepada siapa pun.

## Struktur minimum

``` text
CariKostKita-API/
├── main.py
├── requirements.txt
├── .gitignore
└── README.md
```

## Dependencies

`requirements.txt` starter:

``` text
fastapi
supabase
```

Untuk produksi, pin versi yang sudah diuji dan simpan lockfile sesuai
workflow tim.

## Environment variables Vercel

``` dotenv
SUPABASE_DB_URL=
SUPABASE_DB_KEY=
SUPABASE_STORAGE_URL=
SUPABASE_STORAGE_KEY=
```

Isi nilainya dari project yang sesuai. Jangan masukkan placeholder atau
nilai rahasia ke repo.

## Deploy

1.  Push source ke GitHub.
2.  Buka Vercel dan import repository.
3.  Pastikan root directory berisi `main.py` dan `requirements.txt`.
4.  Biarkan Vercel mendeteksi FastAPI sesuai dokumentasi runtime
    terbaru.
5.  Tambahkan environment variables untuk environment yang diperlukan.
6.  Deploy dan periksa build/function logs.
7.  Tes `/health`, lalu tes database dengan endpoint internal/read-only
    berdasarkan schema aktual.
8.  Pasang domain custom setelah deployment berhasil dan ikuti instruksi
    DNS/TLS Vercel.

## Tes lokal

Aktifkan virtual environment, install dependencies, set environment
variables lokal yang tidak di-commit, lalu:

``` bash
uvicorn main:app --reload
```

## Troubleshooting

-   **Build gagal:** cek runtime yang didukung, dependencies, root
    directory, dan logs.
-   **Variable kosong:** cocokkan nama persis, environment, lalu
    redeploy.
-   **Database gagal:** verifikasi URL/key Project A, Data API, schema,
    dan RLS. Jangan menonaktifkan RLS.
-   **Storage gagal:** verifikasi URL/key Project B, bucket, policy, dan
    flow autentikasi lintas project.
-   **Timeout:** kurangi pekerjaan per request, gunakan pagination,
    hindari upload besar melalui function, dan cek batas runtime Vercel.

## Migrasi Laravel

1.  Catat route dan perilaku Laravel yang digunakan klien.
2.  Pertahankan Laravel saat membangun FastAPI.
3.  Implementasikan endpoint per kelompok.
4.  Tes parity terhadap perilaku lama.
5.  Pindahkan klien satu per satu.
6.  Pantau error dan siapkan rollback.
7.  Hentikan Laravel hanya setelah semua klien terverifikasi.
