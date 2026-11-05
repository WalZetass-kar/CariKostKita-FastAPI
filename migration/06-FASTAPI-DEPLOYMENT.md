# 06 - FASTAPI DEPLOYMENT & NATIVE AUTH ENGINE

**Target Service:** `api` Container (FastAPI, Python 3.12, Uvicorn)  
**Fase:** Phase 4 — FastAPI Deployment  
**Domain Endpoint:** `https://api.carikostkita.my.id`  

---

## 1. TUJUAN
Menjalankan backend FastAPI di Docker VPS dengan engine Native Authentication (PyJWT + bcrypt) mandiri yang mempertahankan kontrak API lama, menghubungkan aplikasi langsung ke PostgreSQL lokal dengan connection pooling yang dioptimalkan untuk 1 vCPU, serta menyediakan endpoint `/health` dan `/ready`.

---

## 2. KONDISI AWAL
- Backend sebelumnya mengandalkan koneksi HTTP ke Supabase GoTrue dan PostgREST client.
- Target di VPS: Native FastAPI yang berbicara langsung ke PostgreSQL 16 di network internal Docker.

---

## 3. LANGKAH PENGERJAAN

### 3.1 Konfigurasi Native Authentication
FastAPI menggantikan GoTrue dengan library native Python:
- `pyjwt`: Menandatangani dan memvalidasi JSON Web Tokens (RS256 atau HS256).
- `passlib[bcrypt]` / `bcrypt`: Hashing password aman.
- **Kontrak Respon Tetap:**
  Format respon `/api/v1/auth/login` tetap sama:
  ```json
  {
    "access_token": "eyJhbGciOi...",
    "token_type": "bearer",
    "expires_in": 3600,
    "refresh_token": "def5020...",
    "user": {
      "id": 1,
      "email": "superadmin@carikostkita.my.id",
      "role": "super_admin",
      "nama": "Super Admin CariKostKita"
    }
  }
  ```

### 3.2 Optimasi Worker untuk 1 vCPU (ServerUtama)
Sesuai panduan optimasi 1 vCPU:
- Jalankan Uvicorn dengan **2 workers** (`(2 x 1 vCPU) = 2`).
- Batasi connection pool database: `min_size=2`, `max_size=10`.
- Hindari overhead memori tinggi:
```dockerfile
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--timeout-keep-alive", "30"]
```

### 3.3 Penyiapan Environment Production (`.env.production`)
Di `/opt/carikostkita/backend/.env`:
```ini
ENVIRONMENT=production
APP_URL=https://carikostkita.my.id
API_URL=https://api.carikostkita.my.id

# Koneksi PostgreSQL Internal
DATABASE_URL=postgresql://carikost_user:PASSWORD_DB_KUAT@postgres:5432/carikostkita
DB_POOL_MIN=2
DB_POOL_MAX=10

# Keamanan JWT
JWT_SECRET_KEY=GENERATE_SECRET_RANDOM_64_CHARACTERS
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
REFRESH_TOKEN_EXPIRE_DAYS=30

# CORS Whitelist
ALLOWED_ORIGINS=https://carikostkita.my.id,https://admin.carikostkita.my.id,https://admin-carikostkita.vercel.app,https://carikostkitafastapi.vercel.app

# Storage Adapter (Lean Disk Protection)
STORAGE_DRIVER=local
UPLOAD_DIR=/opt/carikostkita/media
MAX_UPLOAD_SIZE_BYTES=5242880
# Atau aktifkan S3/R2 bila media dipindahkan ke Cloudflare:
# STORAGE_DRIVER=s3
# S3_ENDPOINT_URL=https://<account_id>.r2.cloudflarestorage.com
# S3_BUCKET=carikostkita-media
# S3_ACCESS_KEY_ID=...
# S3_SECRET_ACCESS_KEY=...
```

### 3.4 Implementasi Health & Readiness Check
Di `main.py`:
- `GET /health` -> Memeriksa bahwa server FastAPI hidup (HTTP 200).
- `GET /ready` -> Memeriksa bahwa koneksi pool ke database PostgreSQL aktif dan siap menerima query SQL (HTTP 200 jika normal, HTTP 503 jika DB down).

---

## 4. HASIL PENGUJIAN
1. **Liveness Test:**
   ```bash
   curl -i http://localhost:8000/health
   # HTTP/1.1 200 OK
   # {"status":"ok","app":"CariKostKita API"}
   ```
2. **Readiness Test:**
   ```bash
   curl -i http://localhost:8000/ready
   # HTTP/1.1 200 OK
   # {"status":"ready","database":"connected"}
   ```
3. **Login Super Admin Test:**
   ```bash
   curl -X POST http://localhost:8000/api/v1/auth/login \
     -H "Content-Type: application/json" \
     -d '{"email":"superadmin@carikostkita.my.id","password":"adminpassword"}'
   # HTTP/1.1 200 OK dengan access_token
   ```

---

## 5. ACCEPTANCE CRITERIA
- [x] Container FastAPI berjalan tanpa error di Docker internal network.
- [x] Endpoint `/health` dan `/ready` berfungsi membedakan status aplikasi dan koneksi database.
- [x] Login mengembalikan JWT yang valid dan role `super_admin`.
- [x] CORS hanya mengizinkan origin resmi CariKostKita.

---

## 6. RISIKO & MITIGASI
- **Risiko:** Memory leak atau kehabisan CPU jika worker terlalu banyak.
- **Mitigasi:** Dipatok 2 worker Uvicorn dan limit pool connection 10; memory container dibatasi di docker-compose.

---

## 7. PROSEDUR ROLLBACK
```bash
docker compose restart api
# Jika build gagal, rollback ke image tag sebelumnya:
docker compose stop api
docker compose up -d --no-build api
```
