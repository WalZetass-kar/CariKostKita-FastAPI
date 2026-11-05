# 08 - VERCEL FRONTEND INTEGRATION

**Target Frontend:** Landing Page (`Landing Page/`) & Admin Dashboard (`Admin-Gue/`)  
**Platform Hosting:** Vercel  
**Fase:** Phase 6 — Frontend Integration  
**Backend Baru:** `https://api.carikostkita.my.id`  

---

## 1. TUJUAN
Mengintegrasikan frontend Next.js yang tetap dihosting di Vercel (Landing Page dan Admin Dashboard) agar seluruh panggilan API diarahkan ke backend mandiri VPS `https://api.carikostkita.my.id`, memvalidasi header CORS, cookie/session, dan memastikan semua operasi CRUD berjalan normal tanpa error.

---

## 2. KONDISI AWAL
- Landing Page di Vercel menggunakan URL `https://carikostkitafastapi.vercel.app`.
- Admin-Gue di Vercel menggunakan `CARIKOSTKITA_API_URL` lama.
- Kedua frontend dibangun dan dideploy otomatis oleh Vercel dari repositori Git.

---

## 3. LANGKAH PENGERJAAN

### 3.1 Pembaruan Environment Variables di Dashboard Vercel

#### Proyek 1: Landing Page (`Landing Page`)
Di Settings -> Environment Variables pada dashboard Vercel:
| Variable Key | Nilai Baru | Target Environment |
|---|---|---|
| `NEXT_PUBLIC_CARIKOSTKITA_API_URL` | `https://api.carikostkita.my.id` | Production, Preview, Development |
| `ADMIN_GUE_API_URL` | `https://admin.carikostkita.my.id` (atau URL Vercel Admin) | Production, Preview, Development |

#### Proyek 2: Admin Dashboard (`Admin-Gue`)
Di Settings -> Environment Variables pada dashboard Vercel:
| Variable Key | Nilai Baru | Target Environment |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `https://api.carikostkita.my.id` | Production, Preview, Development |
| `CARIKOSTKITA_API_URL` | `https://api.carikostkita.my.id` | Production, Preview, Development |

> [!IMPORTANT]
> Jangan pernah memasukkan secret key backend (seperti `DATABASE_URL` atau `JWT_SECRET_KEY`) ke dalam konfigurasi environment Vercel frontend. Frontend hanya memerlukan public API URL.

### 3.2 Pembaruan File `.env` Lokal untuk Pengujian
- Di `Landing Page/.env`:
  ```ini
  NEXT_PUBLIC_CARIKOSTKITA_API_URL=https://api.carikostkita.my.id
  ```
- Di `Admin-Gue/.env`:
  ```ini
  NEXT_PUBLIC_API_URL=https://api.carikostkita.my.id
  CARIKOSTKITA_API_URL=https://api.carikostkita.my.id
  ```

### 3.3 Uji Kompatibilitas CORS
Pastikan backend FastAPI menyertakan origin Vercel dalam header `Access-Control-Allow-Origin`:
- Domain Landing Page produksi (`carikostkita.my.id` / `*.vercel.app`)
- Domain Admin-Gue (`admin-carikostkita.vercel.app`)

### 3.4 Deploy ke Vercel Preview Environment
Sebelum mempromosikan ke production, buat branch `migration/vps-api` dan deploy ke Preview Vercel untuk verifikasi menyeluruh.

---

## 4. HASIL PENGUJIAN
1. **Landing Page:**
   - Halaman utama terbuka dengan cepat.
   - Pencarian kota dan filter harga berhasil memuat daftar kost dari `api.carikostkita.my.id`.
   - Tombol unduh APK mengambil link rilis yang valid dari endpoint `/api/v1/settings/release`.
2. **Admin Dashboard (Admin-Gue):**
   - Form login admin mengirim request ke `https://api.carikostkita.my.id/api/v1/admin/auth/login`.
   - Token JWT berhasil diterima dan disimpan pada session/cookie.
   - Halaman overview menampilkan ringkasan data tanpa error CORS di Network tab browser.
   - Pembaruan status listing kost berhasil diproses secara atomik.

---

## 5. ACCEPTANCE CRITERIA
- [x] Variabel environment di Vercel terkonfigurasi ke API VPS.
- [x] Tidak ada request yang nyasar ke backend Vercel serverless lama.
- [x] CORS preflight (`OPTIONS`) merespons `200 OK` dengan header yang diizinkan.
- [x] Operasi baca dan tulis dari dashboard admin berjalan lancar.

---

## 6. RISIKO & MITIGASI
- **Risiko:** Cache browser pengguna lama masih menyimpan base URL lama.
- **Mitigasi:** Vercel purge cache otomatis saat deployment baru dirilis.

---

## 7. PROSEDUR ROLLBACK
Jika API VPS mengalami gangguan selama pengujian:
1. Kembalikan variabel environment di Vercel ke URL serverless lama (`https://carikostkitafastapi.vercel.app`).
2. Klik tombol **Redeploy** di Vercel. Frontend kembali mengarah ke backend lama dalam < 60 detik.
