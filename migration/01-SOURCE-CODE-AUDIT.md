# 01 - SOURCE CODE AUDIT

**Target:** Audit Repository Backend, Landing Page, Admin Dashboard, dan Android  
**Fase:** Phase 0 — Source Code Audit  
**Tanggal:** 4 November 2026  

---

## 1. TUJUAN
Memetakan seluruh arsitektur kode sumber, modul router, kontrak data, pola autentikasi, serta dependensi di repositori CariKostKita sebelum eksekusi migrasi infrastruktur dimulai.

---

## 2. KONDISI AWAL
- Backend FastAPI berada di folder `app/` dan file `main.py`.
- Frontend Admin Dashboard berbasis Next.js berada di folder `Admin-Gue/`.
- Frontend Landing Page berbasis Next.js berada di folder `Landing Page/`.
- Aplikasi Android native (Java) berada di folder `CariKostKita mobile app/`.
- Backend saat ini berinteraksi dengan database via Supabase Python SDK (`supabase-py`) dan HTTP proxy auth ke Supabase GoTrue.

---

## 3. AUDIT KOMPONEN SISTEM

### 3.1 Backend FastAPI (`app/` & `main.py`)
- **Framework:** FastAPI 0.117+, Uvicorn, Python 3.12+.
- **Modul Router Utama:**
  - `auth_routes.py`: Endpoint `/api/v1/auth/login`, `/signup`, `/refresh`, `/google`, `/recovery`.
  - `auth.py`: Dependency injection `get_current_user`, `get_authenticated_context`, validasi JWT Bearer token, dan identity bridge.
  - `kosts.py`: Endpoint katalog publik `/api/v1/kost`, detail kost `/api/v1/kost/{id}`, filter gender/fasilitas/harga.
  - `owner_kosts.py`: Endpoint manajemen kost pemilik `/api/v1/owner/kosts`.
  - `admin_kosts.py` & `admin_bulk_import.py`: Moderasi listing kost, hapus massal, dan import Excel.
  - `admin_auth.py`, `admin_users.py`, `admin_reports.py`, `admin_overview.py`: Manajemen pengguna dan analitik admin.
  - `admin_settings.py`: Pengaturan platform terpusat (brand color, kontak, APK release URL).
  - `favorites.py`, `reviews.py`, `chats.py`, `unread_messages.py`, `surveys.py`: Fitur interaksi pencari dan pemilik.
  - `storage.py`: Endpoint proxy upload avatar `/api/v1/me/avatar`.

### 3.2 Frontend Landing Page (`Landing Page/`)
- **Framework:** Next.js (App Router / Pages), TypeScript, Tailwind CSS.
- **Konsumsi API:** Menggunakan `NEXT_PUBLIC_CARIKOSTKITA_API_URL` dan fallback `ADMIN_GUE_API_URL`.
- **Fitur Kunci:** Menampilkan banner hero, pencarian kost interaktif, listing kost terverifikasi, unduh APK rilis terbaru, dan kontak WhatsApp dukungan.
- **Hosting Target:** Tetap di Vercel.

### 3.3 Frontend Admin Dashboard (`Admin-Gue/`)
- **Framework:** Next.js, React, Tailwind CSS.
- **Konsumsi API:** Menggunakan `CARIKOSTKITA_API_URL` dan `NEXT_PUBLIC_API_URL`.
- **Fitur Kunci:** Autentikasi staf/superadmin, overview KPI (total users, listing, laporan), moderasi laporan kost, verifikasi identitas pemilik, pengaturan konfigurasi platform.
- **Hosting Target:** Tetap di Vercel.

### 3.4 Mobile App (`CariKostKita mobile app/`)
- **Framework:** Native Android (Java), Retrofit2, OkHttp3, Gson.
- **Konfigurasi URL:**
  - Di `app/build.gradle`: `buildConfigField "String", "API_BASE_URL", "\"${apiBaseUrl}\""`.
  - Nilai default dibaca dari `local.properties` atau fallback ke URL produksi.
- **Service API yang Terintegrasi:**
  - `FastApiAuthService.java`
  - `FastApiKostService.java`
  - `FastApiOwnerKostService.java`
  - `FastApiProfileService.java`
  - `FastApiFavoriteService.java`
  - `FastApiChatService.java`
  - `FastApiReviewService.java`
  - `FastApiSurveyService.java`
  - `FastApiAvatarService.java`

---

## 4. TEMUAN KRITIS & KEPUTUSAN ARSITEKTUR
1. **Autentikasi:** Backend sebelumnya mengandalkan GoTrue Supabase. Sesuai keputusan, backend dimigrasikan ke **Native FastAPI Auth** dengan mempertahankan skema respon token JWT (`access_token`, `refresh_token`, `token_type: "bearer"`, `user`) sehingga klien Android, Landing Page, dan Admin-Gue tidak memerlukan perubahan logika parsing.
2. **Koneksi Database:** Beralih dari PostgREST client ke koneksi langsung PostgreSQL (via connection pool internal).
3. **Penyimpanan Media (Batas 38 GB SSD):** Menghindari penyimpanan file besar lokal tanpa batas. Modul upload diarahkan ke S3/R2-compatible storage atau direktori media lokal dengan pembersihan rotasi.

---

## 5. ACCEPTANCE CRITERIA
- [x] Seluruh modul router backend teridentifikasi.
- [x] Variabel environment di semua klien (Landing, Admin, Android) dipetakan.
- [x] Tidak ada dependensi tersembunyi yang tertinggal.
