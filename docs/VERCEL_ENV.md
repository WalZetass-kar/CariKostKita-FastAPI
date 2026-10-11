# Konfigurasi Environment Vercel

Gunakan [vercel.env.example](../vercel.env.example) sebagai daftar yang disalin ke **Vercel → Project Settings → Environment Variables**.

| Variable | Isi dari | Wajib sekarang |
|---|---|---|
| `SUPABASE_DB_URL` | URL Supabase Project A; saat ini nilainya sama dengan `SUPABASE_URL` lokal. | Ya, untuk endpoint Auth/database. |
| `SUPABASE_DB_KEY` | Publishable/anon key Project A dengan hak minimum; saat ini nilainya sama dengan `SUPABASE_KEY` lokal. | Ya. |
| `SUPABASE_STORAGE_URL` | URL Supabase Project B. | Belum dipakai kode saat ini; wajib sebelum endpoint Storage. |
| `SUPABASE_STORAGE_KEY` | Key berhak minimum Project B. | Belum dipakai kode saat ini; wajib sebelum endpoint Storage. |
| `APP_URL` | URL deployment Vercel/custom domain final, bukan localhost. | Opsional saat ini. |
| `APP_ENV` | `production` di environment Production. | Opsional saat ini. |

Jangan salin `APP_KEY`, `DB_*`, `MAIL_*`, `AWS_*`, `SESSION_*`, atau `VITE_*` dari `.env` Laravel ke Project Vercel FastAPI ini. Backend FastAPI tidak membacanya.

Tambahkan variabel untuk `Production` dan `Preview` secara terpisah. Preview tidak boleh menggunakan key/akses produksi kecuali sudah disetujui dan dibatasi.
