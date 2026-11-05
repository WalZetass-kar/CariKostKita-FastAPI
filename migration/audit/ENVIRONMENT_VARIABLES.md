# ENVIRONMENT VARIABLES AUDIT

**Target:** Pemetaan Variabel Lingkungan di Seluruh Komponen Sistem  
**Tanggal:** 4 November 2026  

---

## 1. BACKEND FASTAPI (VPS PRODUCTION)

File: `/opt/carikostkita/backend/.env`
| Variabel | Tipe | Deskripsi & Contoh Nilai | Wajib? |
|---|---|---|---|
| `ENVIRONMENT` | String | `production` | Ya |
| `APP_URL` | URL | `https://carikostkita.my.id` | Ya |
| `DATABASE_URL` | URL | `postgresql://carikost_user:PASSWORD@postgres:5432/carikostkita` | Ya |
| `DB_POOL_MIN` | Int | `2` (Tuned untuk 1 vCPU) | Ya |
| `DB_POOL_MAX` | Int | `10` | Ya |
| `JWT_SECRET_KEY` | Secret | String acak 64 karakter (misal dari `openssl rand -hex 32`) | Ya |
| `JWT_ALGORITHM` | String | `HS256` | Ya |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Int | `1440` (1 Hari) | Ya |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Int | `30` | Ya |
| `ALLOWED_ORIGINS` | CSV | `https://carikostkita.my.id,https://admin.carikostkita.my.id` | Ya |
| `PUBLIC_CONTACT_WHATSAPP` | String | `6281270008899` | Ya |
| `PUBLIC_APK_URL` | URL | Link release APK resmi | Ya |
| `STORAGE_DRIVER` | Enum | `local` atau `s3` (R2) | Ya |
| `UPLOAD_DIR` | Path | `/opt/carikostkita/media` (Jika driver local) | Opsional |

---

## 2. POSTGRESQL CONTAINER (VPS PRODUCTION)

File: `/opt/carikostkita/.env`
| Variabel | Deskripsi |
|---|---|
| `POSTGRES_DB` | `carikostkita` |
| `POSTGRES_USER` | `carikost_user` |
| `POSTGRES_PASSWORD` | Password database yang kuat |
| `PGDATA` | `/var/lib/postgresql/data/pgdata` |

---

## 3. LANDING PAGE (VERCEL NEXT.JS)

File: Dashboard Vercel Settings -> Environment Variables
| Variabel | Nilai Baru |
|---|---|
| `NEXT_PUBLIC_CARIKOSTKITA_API_URL` | `https://api.carikostkita.my.id` |
| `ADMIN_GUE_API_URL` | `https://admin.carikostkita.my.id` (atau domain Admin di Vercel) |

---

## 4. ADMIN DASHBOARD (VERCEL NEXT.JS)

File: Dashboard Vercel Settings -> Environment Variables
| Variabel | Nilai Baru |
|---|---|
| `NEXT_PUBLIC_API_URL` | `https://api.carikostkita.my.id` |
| `CARIKOSTKITA_API_URL` | `https://api.carikostkita.my.id` |

---

## 5. ANDROID APPLICATION (CARIKOSTKITA MOBILE)

File: `CariKostKita mobile app/local.properties` & `app/build.gradle`
| Variabel | Nilai Baru |
|---|---|
| `API_BASE_URL` | `https://api.carikostkita.my.id` |
