# Audit Schema dan Akses — Tahap 0

Status: **PARTIAL / kebijakan RLS dan konfigurasi tetap perlu konfirmasi dashboard**
Tanggal audit: 12 Oktober 2026
Metode: inspeksi source dan query schema read-only `limit(0)` ke Supabase; tidak membaca record atau mengubah database.

## Batas verifikasi

Schema di bawah sebagian berasal dari source/migrasi Android dan sebagian diperiksa langsung melalui PostgREST schema validation (`limit(0)`) memakai key konfigurasi FastAPI. Pemeriksaan ini membuktikan keberadaan/ketiadaan kolom yang diuji, tetapi tidak membuktikan data terlihat, status RLS, policy efektif, trigger, Auth settings, atau bucket. Hal-hal tersebut tetap perlu konfirmasi dashboard dan token pengguna.

## Model data yang teridentifikasi

| Domain | Tabel source yang teridentifikasi | Relasi/kegunaan utama |
|---|---|---|
| Identitas | `users`, `profiles`, `personal_access_tokens` | `profiles.user_id` → `users.id`; Laravel Sanctum dipakai untuk token. |
| Kost | `kosts`, `rooms`, `kost_images` | `kosts.owner_id` → `users.id`; room dan image → kost. |
| Interaksi | `favorites`, `chats`, `messages`, `notifications` | Favorit user-kost; chat melibatkan pencari dan pemilik. |
| Kepercayaan | `survey_requests`, `reviews`, `reports`, `user_reports`, `user_blocks` | Survey, review, laporan, dan pemblokiran. |
| Operasional | `advertisements`, `ad_analytics`, `application_releases`, `platform_settings`, `audit_logs`, `api_logs`, `app_events`, `crash_reports` | Admin, telemetry, release, dan konfigurasi. |

## Entitas prioritas untuk FastAPI

| Endpoint kandidat | Tabel yang perlu dipastikan di dashboard | Kolom penting yang ditemukan pada source |
|---|---|---|
| Daftar/detail kost | `kosts`, `kost_images`, `rooms` | `id`, `owner_id`, `name`, `description`, `address`, `city`, `district`, `price_min`, `price_max`, `gender_type`, `status`, `verification_status`, `thumbnail_url`. |
| Profil aktif | `users`, `profiles` | `users.role`, `status`, `phone/no_hp`, `avatar/avatar_url`; data verifikasi pada profile/source model. |
| Kost pemilik | `kosts` | `owner_id` wajib dibandingkan dengan identitas terverifikasi. |
| Favorit | `favorites` | Relasi user dan kost perlu dikonfirmasi dari migration aktual. |
| Chat | `chats`, `messages` | Hanya peserta percakapan yang boleh membaca/menulis. |

### Hasil verifikasi schema runtime (12 Oktober 2026)

- `chats`: kolom `id`, `kost_id`, `user_id`, `owner_id`, `created_at`, `last_message`, dan `last_message_at` berhasil divalidasi.
- `messages`: kolom `id`, `chat_id`, `sender_id`, `message`, `is_read`, dan `created_at` berhasil divalidasi.
- `chats.pencari_id`, `unread_pencari`, `unread_owner`, `nama_kost`, dan `thumbnail_url` tidak ada pada schema produksi yang diuji. Migrasi dan DTO Android mengasumsikan nama-nama tersebut, sehingga bukan kontrak produksi.
- Filter numerik sampai `2^63-1` diterima dan `2^63` ditolak (`22003`), sedangkan UUID ditolak (`22P02`) untuk `users.id`, `kosts.id/owner_id`, `favorites.id/user_id/kost_id`, `chats.id/kost_id/user_id/owner_id`, `messages.id/chat_id/sender_id`, dan `reports.id/kost_id/reporter_id`. Perilaku ini konsisten dengan signed 64-bit integer; deklarasi SQL persis tetap perlu dikonfirmasi di dashboard. Kolom `users` kandidat `auth_user_id`, `auth_uid`, `auth_id`, `supabase_user_id`, `user_uuid`, dan `uuid` tidak ditemukan.
- Artinya Supabase Auth UUID belum dapat dipetakan aman ke primary key numerik. Route profile/favorites/admin/chat yang membandingkan Auth UUID langsung ke ID domain tidak boleh dianggap terverifikasi hanya karena tes unit/mock lulus.
- Query ini hanya memeriksa nama kolom dan memakai `limit(0)`; tidak ada isi chat/pesan yang dibaca. Status policy/trigger produksi belum diverifikasi.

## Auth dan role yang ditemukan

- Android memanggil endpoint kompatibilitas GoTrue (`/auth/v1/*`) melalui gateway Laravel.
- Route privat Laravel memakai `auth:sanctum`, sehingga token yang diandalkan oleh route bisnis saat ini adalah Laravel Sanctum.
- Role canonical yang dipakai source: `pencari`, `pemilik`, `admin`; alias yang diterima termasuk `user`, `owner`, `pemilik_kost`, dan `developer` (dipetakan ke admin).
- Ownership kost pada policy Laravel: admin/developer atau pemilik dengan `kost.owner_id == user.id`.
- `UNKNOWN`: apakah Supabase Auth Project A benar-benar diaktifkan/digunakan di produksi. Desain FastAPI tidak boleh mengasumsikannya.

## RLS dan Storage

Artefak migrasi Android mendefinisikan RLS/policy untuk `users`, `kosts`, `chats`, `messages`, `activity_logs`, `reports`, `user_blocks`, `user_reports`, `survey_requests`, `reviews`, `app_events`, dan `crash_reports`. Source juga mendefinisikan bucket/policy untuk `kost-images` dan `verification-docs`; layanan Laravel menyebut bucket tambahan `ad-banners`, `user-avatars`, dan `apk-releases`.

Ini bukan bukti konfigurasi Project A atau Project B aktual. Yang wajib diperiksa di dashboard:

- project mana yang menyimpan database dan project mana yang menyimpan tiap bucket;
- daftar bucket, nilai public/private, serta policy `SELECT/INSERT/UPDATE/DELETE` pada `storage.objects`;
- RLS dan policy efektif seluruh tabel yang akan dipakai;
- perbedaan antara integer `users.id` Laravel dengan `auth.uid()` UUID pada policy migrasi Android.

## Temuan risiko

1. **Kritis — kredensial anon tersimpan dalam source lokal** pada dokumentasi Laravel. Nilainya sengaja tidak disalin ke dokumen ini. Nilai tersebut harus dianggap terpapar, segera dirotasi, dipindahkan dari tracked file, dan ditambahkan ke secret scanning.
2. **Kritis — gateway PostgREST Laravel menerima `{table}` dan `{fn}` arbitrer** pada route publik. Ini bertentangan dengan larangan endpoint tabel arbitrer dan tidak boleh dipindahkan apa adanya ke FastAPI.
3. **Kritis — fallback autentikasi gateway dapat memilih pengguna pertama** ketika token tidak dapat diselesaikan. FastAPI wajib menolak token hilang/tidak valid, bukan memakai fallback.
4. **Tinggi — dua representasi schema berbeda**: `database_schema.sql` Android memakai nama lama seperti `kost`/`foto_kost`, sementara Laravel memakai `kosts`/`kost_images`. Schema produksi harus menjadi sumber kebenaran sebelum coding.
5. **Tinggi — Storage B belum terbukti**. Layanan Laravel memakai satu konfigurasi URL/key untuk Storage, sedangkan rancangan target memisahkan Project A dan B.

## Gate Tahap 0

Belum lulus. Lulus setelah dashboard Supabase mengonfirmasi schema, Auth, RLS/policy, bucket, serta kredensial yang telah diputar; dan setelah endpoint klien dipetakan ke kontrak baru tanpa gateway arbitrer.
