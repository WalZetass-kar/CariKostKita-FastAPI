# Prompt Eksekusi Bertahap

Gunakan satu prompt per tahap di coding agent yang bisa membaca
repository. Jangan jalankan semua tahap sekaligus.

## Instruksi umum

Tempelkan ini di awal setiap prompt:

> Kamu mengembangkan backend CariKostKita dengan FastAPI + Vercel +
> Supabase Database Project A + Supabase Storage Project B. Audit
> repository dan konfigurasi terlebih dahulu. Jangan mengarang nama
> tabel/kolom/enum/relasi/bucket/role. Jangan pernah menampilkan atau
> menulis secret ke source code, log, dokumentasi, atau Git. Jangan
> menonaktifkan RLS. Jangan menghapus atau memigrasikan data produksi
> tanpa persetujuan eksplisit. Kerjakan hanya ruang lingkup tahap ini,
> jalankan test, dan laporkan blocker dengan jujur.

## Tahap 0 --- Audit

``` text
Audit aplikasi Android Java, landing Next.js, dashboard admin, Laravel API, Supabase A schema/RLS/Auth, dan Supabase B buckets/policies. Inventarisasi route Laravel dan pemanggilan endpoint oleh klien. Jangan mencetak nilai .env, password, token, atau key. Buat docs/SCHEMA_AUDIT.md, docs/LEGACY_ENDPOINT_MAP.md, dan docs/OPEN_QUESTIONS.md. Tandai hal yang tidak bisa diverifikasi sebagai UNKNOWN. Jangan ubah database atau kode produksi. Laporkan temuan dan blocker.
```

**Gate:** schema dan endpoint lama sudah dipetakan.

## Tahap 1 --- Bootstrap FastAPI

``` text
Buat fondasi FastAPI modular: konfigurasi environment tervalidasi, GET /health, error handling aman, logging tanpa secret, requirements.txt, .gitignore, README, dan test dasar. Pastikan kompatibel dengan panduan FastAPI Vercel terkini. Jangan buat endpoint bisnis dengan tabel yang belum dikonfirmasi. Tes lokal menggunakan uvicorn dan laporkan hasil aktual.
```

**Gate:** health dan test dasar lulus.

## Tahap 2 --- Deploy minimum ke Vercel

``` text
Siapkan repository untuk deployment FastAPI ke Vercel mengikuti dokumentasi runtime terkini. Periksa struktur dan deteksi runtime. Jangan menambahkan vercel.json jika tidak dibutuhkan. Dokumentasikan environment variables tanpa nilainya. Jangan mengklaim sudah deploy jika tidak memiliki akses akun. Laporkan langkah manual jika diperlukan.
```

**Gate:** deployment hidup dan `/health` merespons.

## Tahap 3 --- Integrasi Supabase A

``` text
Integrasikan Supabase Database Project A melalui SDK/Data API HTTPS untuk operasi yang didukung. Audit URL/key tanpa mencetak nilainya. Implementasikan satu endpoint read-only menggunakan tabel yang sudah dikonfirmasi, select kolom eksplisit, limit, response model, error handling, dan tes. Pertahankan RLS. Jangan menulis/menghapus data produksi.
```

**Gate:** read-only berhasil dengan policy benar.

## Tahap 4 --- Auth dan role

``` text
Audit login aktual. Jika menggunakan Supabase Auth Project A, verifikasi access token dengan mekanisme resmi; jangan sekadar decode JWT. Implementasikan current_user, role authorization, dan ownership check sesuai schema. Jangan percaya user_id/role dari request body. Tes tanpa token, token invalid/expired, pencari, pemilik, admin, dan akses lintas pemilik.
```

**Gate:** tes auth dan penolakan akses lulus.

## Tahap 5 --- Endpoint kost

``` text
Gunakan schema audit dan endpoint map untuk membuat daftar/detail kost dan endpoint pemilik yang benar-benar didukung schema. Tambahkan pagination, validasi filter, select kolom eksplisit, aturan status publikasi, ownership check, response model, dan tes positif/negatif. Jangan buat schema atau dummy data baru.
```

**Gate:** data asli tampil tanpa membocorkan listing privat.

## Tahap 6 --- Storage B

``` text
Audit bucket dan policies Project B. Implementasikan flow Storage yang aman. Jangan menganggap token Project A otomatis sah pada Project B. Evaluasi signed upload URL atau flow auth/policy eksplisit. Validasi tipe/ukuran/path file. Jangan membuat bucket privat menjadi publik. Hindari proxy file besar lewat Vercel Function. Tambahkan tes akses.
```

**Gate:** upload/download lulus dan izin sesuai.

## Tahap 7 --- Fitur lanjutan

``` text
Implementasikan profil, favorit, approval admin, chat, notifikasi, dan pengaturan hanya jika schema audit mengonfirmasinya. Kerjakan satu fitur per commit. Dokumentasikan endpoint, role, status code, dan tes. Batasi chat pada peserta percakapan. Evaluasi Supabase Realtime untuk realtime, bukan request HTTP yang ditahan.
```

**Gate:** semua role dan skenario negatif lulus.

## Tahap 8 --- Integrasi klien

``` text
Telusuri Android Java, landing Next.js, dan dashboard admin. Ganti pemanggilan Laravel hanya jika endpoint FastAPI ekuivalen telah diuji. Gunakan base URL per environment. Jangan masukkan secret backend ke browser atau APK. Pertahankan UI yang tidak berkaitan dan tes error/loading/empty state.
```

**Gate:** semua klien memakai API yang sama.

## Tahap 9 --- Hardening

``` text
Audit secret scanning, RLS, auth, authorization, ownership, CORS, input validation, pagination, rate limiting bila tersedia, logging redaction, dependency versions, Vercel environment, timeout, dan rollback. Buat docs/RELEASE_CHECKLIST.md dan docs/ROLLBACK_PLAN.md. Tandai tes yang belum dijalankan sebagai NOT RUN. Jangan matikan Laravel sebelum semua acceptance criteria lulus.
```

## Format laporan setiap tahap

``` text
Tahap:
Status: PASS / FAIL / BLOCKED
File dibuat/diubah:
Perintah test:
Hasil test aktual:
Environment variable yang diperlukan (nama saja):
Risiko atau blocker:
Langkah berikutnya:
```
