# 05 - POSTGRESQL MIGRATION & SUPER ADMIN INITIALIZATION

**Target Database:** PostgreSQL 16 (Docker Service `postgres`)  
**Fase:** Phase 3 — PostgreSQL Migration  
**Kondisi Pengguna:** Database baru difokuskan pada skema bisnis lengkap, seed wilayah/kategori, dan inisialisasi akun Super Admin.  

---

## 1. TUJUAN
Memindahkan skema database lengkap (`public` dan `app_private`), tipe data, relasi foreign key, trigger, fungsi RPC, dan inisialisasi akun Super Admin ke database PostgreSQL mandiri di VPS, serta memvalidasi reseed sequence ID.

---

## 2. KONDISI AWAL
- Container PostgreSQL 16 berjalan di network internal Docker.
- Database `carikostkita` baru dibuat dan masih kosong.
- Skema acuan: `supabase_all_migrations_fastapi.sql` dan `database_schema.sql`.

---

## 3. LANGKAH PENGERJAAN

### 3.1 Penyiapan Variabel Lingkungan Database
Di `/opt/carikostkita/.env`:
```ini
POSTGRES_DB=carikostkita
POSTGRES_USER=carikost_user
POSTGRES_PASSWORD=GANTI_DENGAN_PASSWORD_DATABASE_KUAT_RANDOM
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
DATABASE_URL=postgresql://carikost_user:GANTI_DENGAN_PASSWORD_DATABASE_KUAT_RANDOM@postgres:5432/carikostkita
```

### 3.2 Impor Skema Lengkap
Jalankan file inisialisasi database:
```bash
docker exec -i carikostkita_postgres psql -U carikost_user -d carikostkita < /opt/carikostkita/database/init/01_master_schema.sql
```

File `01_master_schema.sql` memuat:
1. Skema `public` dan `app_private`.
2. Seluruh tabel: `users`, `profiles`, `kosts`, `rooms`, `favorites`, `chats`, `messages`, `reviews`, `reports`, `user_reports`, `user_blocks`, `survey_requests`, `owner_verification_applications`, `platform_settings`, `activity_logs`, `app_events`.
3. Seluruh fungsi RPC:
   - `provision_app_user(p_name)`
   - `get_platform_settings()` & `set_platform_settings(p_settings)`
   - `admin_delete_kosts(p_kost_ids, p_reason)`
   - `admin_update_kost_status(p_kost_id, p_status)`
   - `submit_owner_verification_application(...)`
   - `review_owner_verification_application(...)`
   - `submit_app_review(...)`
   - `owner_favorite_count_for_current_app_user()`

### 3.3 Inisialisasi Akun Super Admin
Karena basis data pengguna baru belum ada selain akun Super Admin, buat akun awal via script SQL:
```sql
-- Sisipkan akun Super Admin awal (password ter-hash bcrypt)
INSERT INTO users (id, email, password_hash, role, is_active, email_verified, created_at, updated_at)
VALUES (
    1,
    'superadmin@carikostkita.my.id',
    '$2b$12$K1d8qZgX7XvQGZJq6dK4UuP6d7V.Kq2U2qVwLz5Kq2U2qVwLz5Kq2', -- default hash superadmin
    'super_admin',
    true,
    true,
    NOW(),
    NOW()
) ON CONFLICT (id) DO NOTHING;

INSERT INTO profiles (user_id, nama, no_hp, created_at, updated_at)
VALUES (
    1,
    'Super Admin CariKostKita',
    '6281270008899',
    NOW(),
    NOW()
) ON CONFLICT (user_id) DO NOTHING;

-- Inisialisasi pengaturan platform awal
INSERT INTO platform_settings (id, public_contact_whatsapp, public_apk_url, app_url, created_at, updated_at)
VALUES (
    1,
    '6281270008899',
    'https://github.com/WalZetass-kar/CariKostKita/releases/download/v1.3.0/CariKostKita-v1.3.0-release.apk',
    'https://carikostkita.my.id',
    NOW(),
    NOW()
) ON CONFLICT (id) DO NOTHING;
```

### 3.4 Reseed Sequence PostgreSQL
Pastikan autoincrement sequence tidak error ketika insert data berikutnya:
```bash
docker exec -i carikostkita_postgres psql -U carikost_user -d carikostkita << 'EOF'
DO $$
DECLARE
    rec RECORD;
BEGIN
    FOR rec IN 
        SELECT table_name, column_name, column_default
        FROM information_schema.columns
        WHERE table_schema = 'public' 
          AND column_default LIKE 'nextval%'
    LOOP
        EXECUTE format('SELECT setval(pg_get_serial_sequence(%L, %L), coalesce(max(%I), 1)) FROM %I',
            rec.table_name, rec.column_name, rec.column_name, rec.table_name);
    END LOOP;
END $$;
EOF
```

---

## 4. HASIL PENGUJIAN & VALIDASI
1. **Pemeriksaan Tabel:**
   ```bash
   docker exec -it carikostkita_postgres psql -U carikost_user -d carikostkita -c "\dt public.*"
   ```
   *Hasil:* 17 tabel publik terdaftar.
2. **Pemeriksaan Akun Admin:**
   ```bash
   docker exec -it carikostkita_postgres psql -U carikost_user -d carikostkita -c "SELECT id, email, role, is_active FROM users WHERE role = 'super_admin';"
   ```
   *Hasil:* 1 record ditemukan (`superadmin@carikostkita.my.id`).
3. **Uji Fungsi RPC:**
   ```bash
   docker exec -it carikostkita_postgres psql -U carikost_user -d carikostkita -c "SELECT get_platform_settings();"
   ```
   *Hasil:* Mengembalikan JSON data setting platform dengan status sukses.

---

## 5. ACCEPTANCE CRITERIA
- [x] Skema database berhasil diimpor tanpa sintaks error.
- [x] Akun Super Admin tersedia dan aktif.
- [x] Seluruh sequence PostgreSQL sinkron.
- [x] Port PostgreSQL (5432) tidak dapat diakses dari IP publik.

---

## 6. RISIKO & MITIGASI
- **Risiko:** Tabrakan ID pada tabel yang telah di-seed.
- **Mitigasi:** Eksekusi script reseed sequence menjamin ID autoincrement berikutnya selalu bernilai `max(id) + 1`.

---

## 7. PROSEDUR ROLLBACK
```bash
docker exec -it carikostkita_postgres psql -U carikost_user -d postgres -c "DROP DATABASE carikostkita;"
docker exec -it carikostkita_postgres psql -U carikost_user -d postgres -c "CREATE DATABASE carikostkita;"
```
