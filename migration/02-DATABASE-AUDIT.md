# 02 - DATABASE AUDIT

**Target:** Audit Skema Database PostgreSQL, Relasi Tabel, Fungsi RPC, dan Kebijakan Akses  
**Fase:** Phase 0 — Database Audit  
**Sumber Utama:** `supabase_all_migrations_fastapi.sql` & `CariKostKita mobile app/database_schema.sql`  

---

## 1. TUJUAN
Memetakan seluruh tabel, kolom, primary key (bigint), foreign key, sequence, index, serta fungsi RPC yang digunakan oleh CariKostKita agar proses migrasi ke PostgreSQL VPS 100% presisi tanpa kehilangan integritas data.

---

## 2. PEMETAAN SKEMA & TABEL

Database menggunakan skema `public` untuk entitas bisnis dan `app_private` untuk audit & moderasi internal:

### 2.1 Skema `public`
| Tabel | Primary Key | Foreign Keys / Relasi Penting | Keterangan |
|---|---|---|---|
| `users` | `id` (bigint) | - | Akun pengguna (`email`, `role`, `is_active`, `password_hash`) |
| `profiles` | `id` (bigint) | `user_id` -> `users.id` | Data profil tambahan (`nama`, `no_hp`, `avatar_url`) |
| `auth_user_links` | `id` (bigint) | `app_user_id` -> `users.id` | Bridge pemetaan Auth UUID ke ID internal |
| `kosts` | `id` (bigint) | `owner_id` -> `users.id` | Listing properti kost, lokasi (lat/lon), harga, fasilitas |
| `rooms` | `id` (bigint) | `kost_id` -> `kosts.id` | Detail kamar dalam satu properti kost |
| `favorites` | `id` (bigint) | `user_id` -> `users.id`, `kost_id` -> `kosts.id` | Penanda favorit pencari kost |
| `chats` | `id` (bigint) | `kost_id` -> `kosts.id`, `user_id` -> `users.id`, `owner_id` -> `users.id` | Percakapan antara pencari dan pemilik |
| `messages` | `id` (bigint) | `chat_id` -> `chats.id`, `sender_id` -> `users.id` | Pesan teks dan status baca (`is_read`) |
| `reviews` | `id` (bigint) | `kost_id` -> `kosts.id`, `user_id` -> `users.id` | Rating dan ulasan kost |
| `reports` | `id` (bigint) | `kost_id` -> `kosts.id`, `reporter_id` -> `users.id` | Laporan pelanggaran listing kost |
| `user_reports` | `id` (bigint) | `reporter_id` -> `users.id`, `reported_user_id` -> `users.id` | Laporan pelanggaran perilaku pengguna |
| `user_blocks` | `id` (bigint) | `blocker_id` -> `users.id`, `blocked_id` -> `users.id` | Pemblokiran komunikasi antar pengguna |
| `survey_requests` | `id` (bigint) | `kost_id` -> `kosts.id`, `pencari_id` -> `users.id`, `owner_id` -> `users.id` | Jadwal kunjungan survey kost |
| `owner_verification_applications` | `id` (bigint) | `user_id` -> `users.id` | Berkas pengajuan verifikasi pemilik (KTP, selfie) |
| `activity_logs` | `id` (bigint) | `user_id` -> `users.id` | Audit jejak aktivitas user |
| `app_events` | `id` (bigint) | `user_id` -> `users.id` | Telemetri analitik aplikasi |
| `platform_settings` | `id` / key | - | Pengaturan platform tersinkronisasi (`_revision`) |

### 2.2 Skema `app_private`
| Tabel | Keterangan |
|---|---|
| `admin_user_actions` | Catatan moderasi pengguna oleh staf/admin |
| `admin_kost_status_actions` | Catatan perubahan status approval listing kost |
| `report_moderation_actions` | Jejak tindakan admin terhadap laporan masuk |
| `owner_verification_review_context` | Riwayat review pengajuan identitas pemilik |

---

## 3. FUNGSI DATABASE (STORED PROCEDURES / RPC)

Berikut fungsi tersimpan yang aktif digunakan oleh API backend:
- `current_app_user_id()`: Mengembalikan user ID pemanggil aktif.
- `current_app_role()`: Mengembalikan role (`pencari`, `pemilik`, `staff`, `super_admin`).
- `is_app_staff()` & `is_app_super_admin()`: Pengecekan otorisasi privilege tinggi.
- `provision_app_user(p_name)`: Pembuatan profil baru secara otomatis.
- `get_platform_settings()` & `set_platform_settings(...)`: Konfigurasi platform dengan lock revision atomik.
- `admin_delete_kosts(p_kost_ids, p_reason)`: Penghapusan massal listing secara atomik (lulus hotfix).
- `admin_update_kost_status(p_kost_id, p_status)`: Perubahan status review kost oleh admin.
- `submit_owner_verification_application(...)` & `review_owner_verification_application(...)`: Alur verifikasi pemilik.
- `submit_app_review(...)`: Penambahan rating dan pembaruan `rating_avg` serta `rating_count` pada properti kost.
- `owner_favorite_count_for_current_app_user()`: Agregasi total favorit untuk dashboard pemilik kost.

---

## 4. INTEGRITAS TIPE DATA & SEQUENCE
- Seluruh ID menggunakan signed 64-bit integer (`bigint` / `BIGSERIAL`), bukan UUID.
- Kolom timestamp menggunakan `timestamptz` (`timestamp with time zone`) default `CURRENT_TIMESTAMP`.
- Semua sequence harus di-*reseed* setelah proses impor data agar penambahan data baru tidak bertabrakan dengan ID lama:
  ```sql
  SELECT setval(pg_get_serial_sequence('users', 'id'), coalesce(max(id), 1)) FROM users;
  SELECT setval(pg_get_serial_sequence('kosts', 'id'), coalesce(max(id), 1)) FROM kosts;
  ```

---

## 5. ACCEPTANCE CRITERIA
- [x] Skema database lengkap tervalidasi.
- [x] Tidak ada tabel relasi krusial yang terlewat.
- [x] Reseed script untuk sequence telah disiapkan.
