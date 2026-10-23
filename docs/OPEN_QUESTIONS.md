# Pertanyaan Terbuka dan Blocker — Tahap 0

Status: **OPEN**

## Bukti baru dari probe baca-saja (12 Oktober 2026)

- `SUPABASE_URL` (Auth/database) dan `SUPABASE_STORAGE_URL` mengarah ke dua
  proyek berbeda. Key Storage terdekode sebagai role `anon`; nilai key tidak
  dicatat di dokumen.
- Metadata bucket di proyek Storage mengembalikan `NoSuchBucket` untuk
  `kost-images`, `user-avatars`, dan `verification-docs`. Probe yang sama pada
  proyek database juga tidak menemukan ketiga bucket tersebut.
- FastAPI avatar menolak konfigurasi lintas proyek dengan
  `503 STORAGE_AUTH_PROJECT_MISMATCH`, karena JWT pengguna dari Auth/database
  tidak membuktikan identitas pada proyek Storage terpisah. Tidak ada bucket
  atau policy yang dibuat/diubah selama audit.
- RPC penghapusan akun Android masih menggunakan UUID Auth sebagai ID domain:
  `admin_delete_user(uuid)` menghapus `users` dengan membandingkan `id::text`
  ke UUID, sedangkan schema runtime yang diaudit memakai `users.id bigint` dan
  identity bridge `auth_user_links`. `delete_my_account()` juga menghapus
  relasi domain dengan `auth.uid()` alih-alih `current_app_user_id()`. Jangan
  membungkus kedua RPC itu sebagai endpoint FastAPI atau mengalihkan klien
  sebelum operasi penghapusan ditulis ulang untuk bridge, dependensi/FK setiap
  tabel diperiksa, serta tes atomik memastikan tidak ada data yatim.
- Probe PostgREST baca-saja pada konfigurasi `SUPABASE_DB_*` aktif dengan
  proyeksi `activity_logs(id,user_id,actor_name,action_type,description,
  target_type,target_id,created_at)` mengembalikan `PGRST205` (resource tidak
  ditemukan pada schema cache). Migration lokal
  `20261018_activity_logs_fastapi.sql` kini menyiapkan tabel bigint dan policy
  RLS identity-bridge; migration dan assertion insert/read telah lulus bersama
  fixture identity bridge di PGlite terisolasi. Migration dan schema cache
  production belum tersedia; jangan hubungkan Audit Log Admin-Gue atau
  menganggap log Android sudah tercatat sebelum migration diterapkan dan
  insert/read diuji dengan sesi nyata.
- Proyeksi read-only `users(id,ktp_path,selfie_path,kepemilikan_path)` dan
  `app_events` diterima tanpa membaca baris. Nama kolom `ktp_path`, `selfie_path`,
  dan `kepemilikan_path` adalah nama lama; sejak verifikasi berbasis properti,
  isinya adalah foto tampak depan properti, foto kode lokasi, dan foto kamar.
  Tidak ada KTP/selfie identitas yang dikumpulkan. Probe lanjutan memetakan kolom
  runtime crash (`user_id bigint`, `error_message`, `stack_trace`,
  `device_info jsonb`, `platform`, `app_version`). Endpoint FastAPI dan migration
  `20261019_crash_reports_fastapi.sql` kini disiapkan; migration dan assertion
  own-insert/staff-read lulus di fixture PGlite terisolasi. Policy production
  belum diverifikasi. Jangan anggap crash ingestion sudah cutover APK.
- Probe schema membuktikan `app_events.id` dan `user_id` menerima bigint serta
  menolak nilai di atas rentang int8 (`22003`); UUID Auth bukan ID domain.
  FastAPI kini memakai identity bridge untuk event login, dan migration lokal
  `20261020_analytics_events_fastapi.sql` mengganti policy agar guest hanya
  dapat membuat event tanpa user ID, akun tertaut hanya dapat menulis ID-nya
  sendiri, serta developer/admin saja yang dapat membaca event. Migration dan
  assertion guest/authenticated/admin/moderator lulus fixture PGlite terisolasi;
  belum diterapkan atau diuji pada Supabase production.

### Keputusan operator yang masih diperlukan

1. Pilih apakah Storage akan dikonsolidasikan ke proyek Auth/database (dengan
   bucket dan policy yang sesuai), atau apakah arsitektur lintas proyek akan
   menyediakan autentikasi/RLS yang setara. Jangan gunakan service-role sebagai
   jalan pintas untuk upload klien.
2. Setelah pilihan dibuat, provision bucket dan policy least-privilege, lalu
   validasi upload/read menggunakan sesi Auth pengguna nyata. Sampai bukti itu
   ada, avatar dan dokumen verifikasi belum siap production dan fallback yang
   ada tidak boleh dihapus.

## Harus dijawab sebelum Tahap 1–5

1. Apakah Project A benar memakai Supabase Auth di produksi, atau Laravel Sanctum adalah mekanisme autentikasi resmi?
2. Pemetaan lokal kini dirancang melalui `auth_user_links` dan migration `20261007_auth_identity_bridge.sql`; endpoint menolak akun tanpa tautan dan memakai ID domain hasil bridge. Migration serta assertions telah diuji pada fixture lokal, tetapi bridge belum diterapkan/diverifikasi pada Supabase production. Konfirmasi Auth UUID dan `users.id` yang benar-benar terhubung untuk akun nyata sebelum cutover.
3. Tabel, kolom, enum, trigger, view, function, dan migration mana yang benar-benar ada di Project A produksi? Schema runtime `chats` dan `messages` sudah diverifikasi terbatas; trigger/policy dan tabel lain masih perlu dicocokkan.
4. Tabel mana yang RLS-nya aktif, dan policy efektif untuk anonymous, pencari, pemilik, moderator, admin, serta developer?
5. Status kost apa yang boleh dibaca publik? Kombinasi `status`, `verification_status`, dan `location_verification` perlu aturan produk yang pasti.
6. Role produksi yang valid apa saja? Khususnya status `developer`, `super_admin`, `moderator`, dan `marketing`.
7. Project mana yang memiliki bucket `kost-images`, `verification-docs`, `ad-banners`, `user-avatars`, dan `apk-releases`; masing-masing public atau private?
8. Bagaimana kebijakan lintas Project A → Project B untuk upload/read file? Token A tidak boleh diasumsikan berlaku di B.
9. Endpoint kompatibilitas `rest/v1`/`rpc` mana yang benar-benar dipanggil Android di produksi dan dapat diganti endpoint domain?
10. Kontrak response aktual—terutama pagination, error, dan field yang digunakan UI—apa untuk katalog, profil, favorit, chat, dan admin BFF?

## Tindakan manual untuk owner/admin Supabase

- Di setiap project Supabase, ekspor/rekam daftar tabel, columns, foreign keys, RLS state, dan policies; jangan menaruh key ke dokumen.
- Rekam daftar bucket beserta public flag dan policy `storage.objects`.
- Konfirmasi provider Auth, JWT issuer/audience, dan metode verifikasi token yang didukung.
- Rotasi anon key yang telah ditemukan dalam source, hapus dari file terlacak, lalu gunakan environment secret yang sesuai. Audit riwayat Git dan build/release lama bila key pernah dibundel.
- Jalankan tes akses read-only memakai akun anonymous, pencari, pemilik A/B, dan admin; simpan hasil tanpa token atau URL bertanda tangan.

## Keputusan yang disarankan

Jangan mulai endpoint bisnis FastAPI sampai pertanyaan 1–8 selesai. Bootstrap `/health` boleh dimulai setelah secret exposure ditangani, tetapi tidak boleh menyalin gateway generik atau fallback autentikasi Laravel.
