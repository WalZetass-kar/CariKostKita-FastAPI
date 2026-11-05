# 00 - MASTER PLAN MIGRASI INFRASTRUKTUR CARIKOSTKITA

**Status:** Approved for Implementation  
**Target:** Production Migration  
**Strategi:** Incremental Non-Breaking Migration  
**Database Target:** PostgreSQL 16 on VPS (Docker Internal)  
**Backend Target:** FastAPI (Python 3.12 / Native Auth / Uvicorn) on VPS  
**Frontend Hosting:** Vercel (Landing Page & Admin-Gue)  
**Mobile Client:** Android Native (Retrofit to VPS API)  
**Domain API:** `https://api.carikostkita.my.id`  
**IP VPS:** `194.62.248.20` (ServerUtama, Ubuntu 24.04.5 LTS, 1 vCPU, 6 GB RAM, 38 GB SSD)

---

## 1. TUJUAN & LATAR BELAKANG

Memindahkan backend API dan database PostgreSQL CariKostKita dari infrastruktur Supabase & Vercel Serverless ke VPS mandiri, dengan menjaga frontend tetap berjalan di Vercel dan mempertahankan satu kontrak API terpusat untuk aplikasi Android, Landing Page, dan Admin Dashboard.

### Prinsip Utama
1. **Zero Disruption:** Tidak mengubah kontrak REST API yang sudah dikonsumsi oleh aplikasi klien.
2. **Resource Efficiency (1 vCPU, 6 GB RAM):** Membatasi proses berat (FastAPI worker 2, PostgreSQL tuned connection pool, tanpa build proses di VPS).
3. **Storage Safeguard (38 GB SSD):** Menjaga disk VPS tetap lega dengan kompresi WebP, batas upload ketat, dan offloading media ke Cloudflare R2 / S3-compatible storage.
4. **Security Hardening:** PostgreSQL port 5432 tertutup dari internet publik (hanya Docker internal network); firewall UFW ketat; otentikasi SSH public key; Fail2ban aktif.
5. **Native FastAPI Auth:** Migrasi auth langsung ke engine internal FastAPI (PyJWT + bcrypt) untuk efisiensi resource dan independensi penuh dari Supabase GoTrue.

---

## 2. ARSITEKTUR KESELURUHAN

```
+-------------------------------------------------------------+
|                        KLIEN PUBLIK                         |
|  - Android Application (Retrofit: api.carikostkita.my.id)   |
|  - Landing Page Next.js (Vercel: NEXT_PUBLIC_API_URL)       |
|  - Admin Dashboard Next.js (Vercel: NEXT_PUBLIC_API_URL)   |
+-------------------------------------------------------------+
                              |
                     HTTPS (Port 443 / TLS)
                              v
+-------------------------------------------------------------+
|             VPS SERVERUTAMA (194.62.248.20)                 |
|  Ubuntu 24.04.5 LTS | 1 vCPU | 6 GB RAM | 38 GB SSD         |
|  UFW Firewall: 22 (SSH), 80 (HTTP), 443 (HTTPS)             |
|                                                             |
|  +-------------------------------------------------------+  |
|  |           DOCKER NETWORK: internal_network            |  |
|  |                                                       |  |
|  |  +-----------------+        +---------------------+   |  |
|  |  |  NGINX PROXY    | -----> |  FASTAPI APP (api)  |   |  |
|  |  |  - Let's Encrypt| HTTP   |  - Native JWT Auth  |   |  |
|  |  |  - Rate Limiting| :8000  |  - Python 3.12      |   |  |
|  |  |  - Media Cache  |        |  - 2 Workers        |   |  |
|  |  +-----------------+        +---------------------+   |  |
|  |           |                            |              |  |
|  |     Static Media                       | SQL (5432)   |  |
|  |           v                            v              |  |
|  |  +-----------------+        +---------------------+   |  |
|  |  |  MEDIA STORAGE  |        |  POSTGRESQL 16      |   |  |
|  |  |  (Vol / R2 CDN) |        |  - Persistent Vol   |   |  |
|  |  +-----------------+        |  - Schema & RPCs    |   |  |
|  |                             +---------------------+   |  |
|  +-------------------------------------------------------+  |
+-------------------------------------------------------------+
```

---

## 3. MATRIKS TAHAPAN MIGRASI

| Fase | Dokumen Panduan | Status | Target Keluaran |
|---|---|---|---|
| **Phase 0** | `01-SOURCE-CODE-AUDIT.md` & `02-DATABASE-AUDIT.md` | Selesai | Inventaris kode, skema, tabel, endpoint, env |
| **Phase 1** | `03-VPS-SECURITY.md` | Siap Eksekusi | Pengerasan OS, SSH key, UFW, Fail2ban, swap 2 GB |
| **Phase 2** | `04-DOCKER-SETUP.md` | Siap Eksekusi | Docker Compose stack (`nginx`, `api`, `postgres`) |
| **Phase 3** | `05-POSTGRESQL-MIGRATION.md` | Siap Eksekusi | Ekspor/impor skema, inisialisasi superadmin, verifikasi data |
| **Phase 4** | `06-FASTAPI-DEPLOYMENT.md` | Siap Eksekusi | Dockerfile, Native Auth, health/ready check, CORS |
| **Phase 5** | `07-NGINX-SSL-DOMAIN.md` | Siap Eksekusi | Let's Encrypt SSL, Nginx reverse proxy, DNS setup |
| **Phase 6** | `08-VERCEL-INTEGRATION.md` | Siap Eksekusi | Konfigurasi env Vercel untuk Landing & Admin-Gue |
| **Phase 7** | `09-ANDROID-INTEGRATION.md` | Siap Eksekusi | Konfigurasi base URL Android, build APK staging |
| **Phase 8** | `10-PRODUCTION-CUTOVER.md` | Siap Eksekusi | Cutover window, data reconciliation, aktivasi DNS |
| **Phase 9** | `11-BACKUP-RECOVERY.md` & `12-ROLLBACK-PLAN.md` | Siap Eksekusi | Otomatisasi backup harian & SOP tanggap darurat |

---

## 4. DEFINITION OF DONE (DOD)
1. FastAPI beroperasi stabil di VPS di balik Nginx HTTPS (`https://api.carikostkita.my.id`).
2. Endpoint `/health` dan `/ready` mengembalikan status `200 OK`.
3. Database PostgreSQL berjalan di network internal Docker tanpa port 5432 terbuka ke internet.
4. Akun Super Admin dapat login dan mengelola sistem melalui Admin-Gue di Vercel.
5. Landing Page di Vercel dapat memuat katalog kost secara lancar.
6. Aplikasi Android terhubung ke API baru tanpa crash.
7. Backup database harian terjadwal dan teruji prosedur pemulihannya (*restore tested*).
8. Tidak ada sisa ketergantungan wajib pada Supabase di lingkungan produksi.
