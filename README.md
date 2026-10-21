# CariKostKita API

Fondasi backend **FastAPI + Vercel + Supabase** beserta dokumentasi migrasi.

## Jalankan lokal

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
pytest
uvicorn main:app --reload
```

Liveness endpoint tersedia di `GET /health`; OpenAPI tersedia di `/docs`.
API juga memiliki konfigurasi publik landing (`GET /settings`, `GET
/latest-release`), auth adapter Supabase, katalog kost publik, dan operasi favorit
berbasis JWT. Fitur chat, moderasi/Admin, storage, dan sebagian model Android
belum memiliki parity; jangan mematikan koneksi/fallback lama sebelum kontrak,
schema production, dan acceptance test terkait siap.
Salin `.env.example` menjadi `.env` hanya jika suatu tahap yang sudah diaudit
memerlukan koneksi Supabase. Jangan mengisi atau commit secret ke repo.
Untuk daftar environment yang tepat di Vercel, lihat `vercel.env.example` dan
`docs/VERCEL_ENV.md`.

## Konten Landing Page (CMS)

- Durable store: tabel `platform_settings` baris `landing_settings`, diakses
  lewat RPC `get_platform_settings()` / `set_platform_settings(jsonb)` dari
  `supabase_landing_settings_persistence.sql`.
- FastAPI adalah satu-satunya sumber kebenaran. `Admin-Gue/data/db.json`
  hanya cermin dan tidak boleh menimpa nilai yang sudah dikonfirmasi
  database.
- Realtime push memakai kredensial `anon` yang diambil saat runtime dari
  `GET /api/v1/public/settings/realtime`. Backend hanya melayankannya bila
  role JWT key tersebut persis `anon`; key `service_role` tidak pernah
  keluar dari server. Env `NEXT_PUBLIC_SUPABASE_*` tetap opsional.
- Penyimpanan yang gagal durabel menghasilkan `503` yang terlihat di
  dashboard, bukan "tersimpan" palsu.

Detail audit dan matriks sinkronisasi: `docs/REALTIME_AUDIT_MATRIX.md`.

## Dokumen

-   `PRD.md` --- kebutuhan produk.
-   `ARCHITECTURE.md` --- rancangan sistem.
-   `API_SPEC.md` --- kontrak endpoint awal.
-   `SECURITY.md` --- aturan keamanan.
-   `DEPLOYMENT_GUIDE.md` --- panduan lokal dan Vercel.
-   `EXECUTION_PROMPTS.md` --- prompt bertahap untuk coding agent.
-   `ACCEPTANCE_TESTS.md` --- checklist verifikasi.
-   `docs/` --- hasil audit, checklist rilis, dan rollback plan.

## Keputusan penting

-   Supabase A = database utama; Supabase B = Storage.
-   Jangan mengarang nama tabel/kolom/bucket; audit schema aktual
    dahulu.
-   Gunakan Supabase SDK/Data API melalui HTTPS untuk operasi yang
    didukung, bukan koneksi PostgreSQL langsung port 5432 dari shared
    hosting.
-   Jangan masukkan secret/service-role key ke Git, Android, atau
    browser.
-   Jangan matikan RLS.
-   Migrasikan Laravel bertahap; jangan hapus sebelum endpoint dan semua
    klien lulus tes.
