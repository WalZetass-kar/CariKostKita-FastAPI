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
- Endpoint `GET /api/v1/favorites/availability` memakai identity bridge untuk membaca favorite sendiri, lalu membatasi lookup kost melalui JWT/RLS; hanya `APPROVED` + `TERSEDIA` dinyatakan tersedia. Assertion `favorite_availability_assertions.sql` lulus di PGlite: kost pending tak terlihat bagi pencari lain dan daftar favorite user kedua tetap terisolasi. Verifikasi policy production tetap belum ada.
- `messages`: kolom `id`, `chat_id`, `sender_id`, `message`, `is_read`, dan `created_at` berhasil divalidasi.
- Endpoint ringkasan unread menghitung pesan `is_read=false` dari selain pengguna aktif. Assertion `unread_messages_assertions.sql` lulus di PGlite setelah identity bridge: tiap peserta melihat hitungan dan preview miliknya sendiri; pesan unread pada percakapan orang lain tidak bocor. Ini menguji fixture policy lokal, bukan policy RLS production.
- `chats.pencari_id`, `unread_pencari`, `unread_owner`, `nama_kost`, dan `thumbnail_url` tidak ada pada schema produksi yang diuji. Migrasi dan DTO Android mengasumsikan nama-nama tersebut, sehingga bukan kontrak produksi.
- Filter numerik sampai `2^63-1` diterima dan `2^63` ditolak (`22003`), sedangkan UUID ditolak (`22P02`) untuk `users.id`, `kosts.id/owner_id`, `favorites.id/user_id/kost_id`, `chats.id/kost_id/user_id/owner_id`, `messages.id/chat_id/sender_id`, dan `reports.id/kost_id/reporter_id`. Perilaku ini konsisten dengan signed 64-bit integer; deklarasi SQL persis tetap perlu dikonfirmasi di dashboard. Kolom `users` kandidat `auth_user_id`, `auth_uid`, `auth_id`, `supabase_user_id`, `user_uuid`, dan `uuid` tidak ditemukan.
- Artinya Supabase Auth UUID belum dapat dipetakan aman ke primary key numerik. Route profile/favorites/admin/chat yang membandingkan Auth UUID langsung ke ID domain tidak boleh dianggap terverifikasi hanya karena tes unit/mock lulus.
- Migration bridge memisahkan policy `anon` untuk kost approved/aktif dari policy authenticated agar public RLS tidak memanggil fungsi identity yang hanya boleh diakses authenticated; fixture PGlite memverifikasi anon tetap dapat membaca listing publik.
- Query ini hanya memeriksa nama kolom dan memakai `limit(0)`; tidak ada isi chat/pesan yang dibaca. Status policy/trigger produksi belum diverifikasi.
- `reports`: `id`, `kost_id`, `reporter_id`, `reason`, `description`, `status`, `created_at`, dan `updated_at` tervalidasi. Kolom legacy Android `owner_id`, `kategori_laporan`, dan `tindakan_admin` tidak ada. Endpoint baru hanya mengirim laporan menggunakan `reason`/`description` dan menurunkan `reporter_id` dari bridge; ini tidak membuktikan policy RLS reports production telah sesuai.
- Probe PostgREST baca-saja pada 12 Oktober 2026 memvalidasi proyeksi ringkasan Admin-Gue `users(id,is_active,role,verification_status)`, `kosts(id,verification_status,status)`, dan `reports(id,status)` dengan `limit=0`. Ini membuktikan nama kolom tersedia pada schema cache, bukan nilai enum/status, visibilitas row, atau policy RLS. `/api/v1/admin/overview` tetap menggunakan JWT staf dan head-count yang dibatasi RLS; akurasi agregat global belum terbukti.
- `user_blocks`: `id`, `blocker_id`, `blocked_id`, dan `created_at` tersedia; filter numerik diterima dan UUID ditolak pada kedua kolom relasi. Migrasi bridge kini memperlakukan relasi ini sebagai bigint serta mengganti policy lama UUID dengan policy yang memberi baca ke dua pihak, insert hanya oleh blocker, dan delete hanya oleh blocker. Ini masih proposal migration lokal, bukan bukti policy production.
- `user_reports`: introspeksi PostgREST tanpa membaca baris memverifikasi `id`, `reporter_id`, `reported_user_id`, `reason`, `details`, `status`, `created_at`, dan `updated_at`; `detail`, `description`, serta `chat_id` tidak tersedia. Endpoint FastAPI baru memvalidasi ID percakapan dari tabel `chats`, menurunkan `reporter_id` dari bridge, lalu hanya mengirim kolom yang cocok ke `user_reports`. Migration bridge kini menutup grants/policy lama pada tabel ini; migration lanjutan memberi INSERT terbatas dan policy pasangan chat. Fixture/migration SQL terkait lulus eksekusi PGlite terisolasi. Keduanya tetap belum diterapkan di produksi.
- `survey_requests`: PostgREST memverifikasi `id`, `kost_id`, `owner_id`, `pencari_id`, `status`, `created_at`, dan `updated_at`; empat ID menerima integer dan menolak UUID. `jadwal`, `catatan`, dan `alasan` tidak ada pada schema yang diuji. Migration `20261013_surveys_fastapi.sql` menambah kolom itu secara nullable untuk menjaga baris lama, membatasi scope baca/tulis ke peserta, menolak pasangan yang diblokir, dan membatasi transisi status. Fixture PGlite menguji insert valid, owner spoofing, duplikasi aktif, serta transisi owner/seeker. Migration belum diterapkan atau diuji dengan token di production.
- `reviews`: PostgREST memverifikasi kolom `id`, `kost_id`, `user_id`, `rating`, `created_at`, dan `updated_at`; tiga ID menerima integer dan menolak UUID, sedangkan nilai rating `32768` ditolak sebagai `smallint` overflow. `nama_user` dan `komentar` belum ada. Kolom agregat `kosts.rating_avg` dan `rating_count` ada. Migration `20261014_reviews_fastapi.sql` menambah kolom tampilan, membuat upsert RPC identity-derived yang mensyaratkan survei `SELESAI`, hanya memberi baca kolom publik untuk listing approved/aktif, serta menghitung ulang agregat. Fixture PGlite memeriksa upsert, eligibility, larangan direct-write, pembatasan user_id, dan rating aggregate. Belum diterapkan atau diverifikasi memakai token produksi.
- Kolom `users.id`, `name`, `role`, `avatar_url`, `created_at`, `is_active`, dan `catatan_revisi` tervalidasi untuk lookup/proyeksi profil. `pengajuan_catatan` tidak tersedia pada `users` produksi. Endpoint kontak privat memakai RLS; RPC profil pemilik publik hanya mengembalikan field tampilan dan mewajibkan pemilik punya listing approved/aktif. Fungsi RPC dan respons lolos fixture lokal, bukan validasi terhadap data akun produksi.
- Migration lokal `20261015_owner_verification_fastapi.sql` menambah tabel catatan permohonan verifikasi pemilik dan RPC yang mengikat ID ke `current_app_user_id()`. Fixture PostgreSQL terisolasi menguji transisi hanya-ke-`PENDING`, duplicate aktif, RLS read, revoke direct writes/sequences, dan proteksi dari GUC palsu; belum diterapkan di production.
- Migration lokal `20261016_admin_report_moderation.sql` memakai kolom laporan `id/status/updated_at` yang sudah diverifikasi dan menyimpan catatan aksi di schema `app_private`; hanya RPC staf yang dapat mengubah status dan menulis riwayat, sedangkan direct write/sequences ke riwayat ditutup. RPC baca latest-action juga staf-only. Fixture menguji actor dari identity mapping, atomisitas status/riwayat, final-state guard, dan penolakan user biasa; belum diterapkan di production.
- `rooms`: kolom `id`, `kost_id`, `name`, `room_type`, `price`, `status`, `created_at`, dan `updated_at` tervalidasi; `kost_images` memiliki `id`, `kost_id`, `url`, `is_primary`, dan `created_at`. Namun request anon read-only dengan `limit=0`/`count=exact` menunjukkan `Content-Range */0`; ini berarti tidak ada baris yang terlihat (tabel kosong atau RLS menyembunyikannya), bukan bukti data tidak ada. Status room dan hubungan harga per-kost belum dapat dipetakan dari data produksi yang terbaca, jadi API katalog Android belum boleh mem-filter/menampilkan harga hasil agregasi seolah sudah tervalidasi.
- `owner_favorite_count()` versi lama membandingkan `kosts.owner_id::text` dengan UUID `auth.uid()::text`, sedangkan introspeksi schema menerima `kosts.owner_id` dan relasi favorite sebagai bigint. Migration lokal `20261021_owner_favorite_count_fastapi.sql` menambah RPC `owner_favorite_count_for_current_app_user()` yang memakai `current_app_user_id()`, membatasi pemanggil ke role `owner`, serta mempertahankan nama lama sebagai wrapper kompatibilitas authenticated-only. Assertion membandingkan count pemilik dengan count lintas user dan menolak non-owner; migration/assertion lulus PGlite dengan identity bridge, tetapi belum diverifikasi pada database production.
- Pengajuan ulang listing kini memiliki RPC `resubmit_kost_for_current_app_user(bigint)` pada migration lokal `20261022_owner_kost_resubmit_fastapi.sql`. Fungsi memeriksa role owner aktif melalui bridge dan memperbarui hanya kost milik pemanggil dengan status `REJECTED` atau `REVISION_REQUIRED`; preflight berhenti jika ID/owner bukan bigint atau kolom status verifikasi hilang. Assertion ownership, status, dan role lulus PGlite bersama identity bridge; production migration/policy belum diverifikasi.
- Pemilik kini dapat mengubah status ketersediaan lewat RPC `update_my_kost_status_for_current_app_user(bigint,text)` pada migration lokal `20261023_owner_kost_status_fastapi.sql`. Preflight mensyaratkan ID/owner bigint, kolom status text/varchar atau enum yang memuat `TERSEDIA` dan `PENUH`; RPC hanya mengizinkan role owner dan listing sendiri. Assertion menutup perubahan listing pihak lain, status tak diizinkan, dan role bukan owner serta lulus PGlite bersama identity bridge untuk kedua varian kolom `text` dan enum; production belum diverifikasi.
- Staff endpoint `PATCH /api/v1/admin/kosts/{kost_id}/status` memakai RPC `admin_update_kost_status(bigint,text)` dari migration lokal `20261024_admin_kost_status_fastapi.sql`. Preflight memeriksa bridge, ID bigint, dan kolom status text/varchar atau enum berisi `TERSEDIA` serta `PENUH`; hanya role `developer`/`admin` dapat mengubah, dan audit status lama/baru ditulis atomik tanpa direct table/sequence access. Assertion memeriksa perubahan, actor, audit, allowlist, dan penolakan moderator; migration serta assertion lulus berurutan dengan identity bridge dan 13 migration FastAPI sebelumnya pada PGlite. Belum diterapkan atau diuji pada production.
- Probe read-only lokal ulang pada 12 Oktober 2026 dengan kredensial `SUPABASE_DB_KEY` hanya memeriksa tipe role JWT (`anon`, tanpa mencetak key), menerima proyeksi kolom terpilih `rooms` dan `kost_images`, tetapi tetap mengembalikan `Content-Range */0`. Ini mengonfirmasi akses anon tidak dapat membuktikan baris kamar ataupun harga listing; jangan menganggap nol sebagai inventaris kosong dan jangan agregasikan `rooms.price` untuk UI sebelum jalur RLS yang sah atau sampel terkontrol tersedia.
- Probe read-only PostgREST pada 12 Oktober 2026 menerima kolom `app_events(id,user_id,event,kost_id,created_at)` tanpa mengambil baris (`limit=0`); filter `id` dan `user_id` pada nilai `2147483648` mendapat 200 dan di atas batas int8 mendapat `22003`, mendukung tipe bigint; `user_id=eq.1` mendapat 200, UUID mendapat `22P02`, dan filter teks `event` serta timestamp `created_at` diterima. Probe tersebut tidak membuktikan nullability/default `user_id`, `kost_id`, atau `created_at`; migration memasang preflight dan akan berhenti sebelum mengubah policy jika event guest/field opsional tidak didukung. Endpoint FastAPI kini menurunkan ID domain lewat identity bridge, bukan menulis Auth UUID. Migration lokal `20261020_analytics_events_fastapi.sql` mengunci guest insert ke `user_id IS NULL`, authenticated insert ke ID bridge pemanggil, serta read hanya untuk developer/admin (moderator ditolak, sesuai route); migration dan assertion guest/authenticated/admin/moderator lulus fixture PGlite terisolasi, tetapi belum diterapkan atau diuji pada production. Fallback Android pada 404 juga meminta `current_app_user_id()` lewat JWT sebelum direct insert dan gagal-tertutup bila bridge tidak tersedia. Untuk `crash_reports`, kolom yang diterima adalah `id`, `created_at`, `user_id`, `app_version`, `platform`, `error_message`, `stack_trace`, dan `device_info`; filter numerik diterima dan UUID ditolak (`22P02`), jadi runtime memakai bigint. Kolom migration/DTO lama `device`, `android_version`, `message`, dan `stacktrace` ditolak. Migration lokal `20261019_crash_reports_fastapi.sql` menutup anon insert, menurunkan actor dari identity bridge, dan memberi baca hanya ke staf; migration serta assertion own-insert/staff-read kini lulus fixture PGlite dengan role developer yang sudah terpasang di fixture. Keduanya belum diterapkan atau diuji pada production.
- Probe Storage metadata read-only menemukan `SUPABASE_STORAGE_URL` mengarah ke proyek berbeda dari `SUPABASE_URL`; key Storage bertipe `anon`, tetapi bucket `kost-images`, `user-avatars`, dan `verification-docs` semuanya menjawab `NoSuchBucket` pada proyek Storage. Upload FastAPI sekarang menolak lintas proyek dengan `STORAGE_AUTH_PROJECT_MISMATCH` agar JWT/RLS Project Auth tidak dikirim ke Project Storage. Tidak ada bucket yang dibuat; penyelarasan proyek, bucket, dan policy harus diputuskan operator.
- Tabel operasional Admin/Landing tersedia sebagian: `platform_settings(id,key,value,updated_at)`, `application_releases(id,version_name,version_code,apk_url,is_latest,created_at,updated_at)`, `advertisements(id,title,image_url,target_url,start_date,end_date,is_active,impressions,clicks,created_at,updated_at)`, `notifications(id,user_id,title,message,is_read,created_at)`, dan `audit_logs(id,action,created_at)`. Query anon `count=exact` pada tabel tersebut menghasilkan `*/0`; ini tidak membedakan tabel kosong dari baris yang disembunyikan RLS. Semantik edit, role, tenant/ownership, status iklan/rilis, serta kontrak audit Admin masih perlu verifikasi sebelum mutasi FastAPI dibuat.
- Probe baca-saja 12 Oktober 2026 menerima proyeksi `advertisements(id,title,impressions,clicks)` dengan `limit=0`. Kandidat `ad_analytics` ada dalam inventaris awal, tetapi proyeksi yang dicoba (`advertisement_id`/`ad_id`, `event_type`/`event`, `platform`, `created_at`) mendapat `42703`; metadata OpenAPI PostgREST juga menolak akses `401`. Karena itu kolom event, RLS, dan RPC atomic untuk impression/click belum diketahui. Counter dasar bukan bukti bahwa penulisan publik langsung aman.
## Auth dan role yang ditemukan

- Android memanggil endpoint kompatibilitas GoTrue (`/auth/v1/*`) melalui gateway Laravel.
- Route privat Laravel memakai `auth:sanctum`, sehingga token yang diandalkan oleh route bisnis saat ini adalah Laravel Sanctum.
- Role canonical yang dipakai source: `pencari`, `pemilik`, `admin`; alias yang diterima termasuk `user`, `owner`, `pemilik_kost`, dan `developer` (dipetakan ke admin).
- Ownership kost pada policy Laravel: admin/developer atau pemilik dengan `kost.owner_id == user.id`.
- `UNKNOWN`: apakah Supabase Auth Project A benar-benar diaktifkan/digunakan di produksi. Desain FastAPI tidak boleh mengasumsikannya.

## RLS dan Storage

Artefak migrasi Android mendefinisikan RLS/policy untuk `users`, `kosts`, `chats`, `messages`, `activity_logs`, `reports`, `user_blocks`, `user_reports`, `survey_requests`, `reviews`, `app_events`, dan `crash_reports`. Source juga mendefinisikan bucket/policy untuk `kost-images` dan `verification-docs`; layanan Laravel menyebut bucket tambahan `ad-banners`, `user-avatars`, dan `apk-releases`.

Probe PostgREST baca-saja pada `activity_logs` mengembalikan `PGRST205` untuk
proyeksi route FastAPI, sehingga tabel/REST publication belum terbukti ada pada
Project A aktif. Migration lokal `20261018_activity_logs_fastapi.sql` membuat
schema `user_id bigint`, membatasi insert ke actor dari identity bridge,
membatasi read ke actor/staf, dan mencabut update/delete. Assertion ada di
`supabase/tests/activity_logs_assertions.sql` dan telah lulus bersama fixture
identity bridge pada PGlite terisolasi; migration belum diterapkan ke
production.

Urutan migration FastAPI lokal yang bergantung pada identity bridge saat ini:
`20261007_auth_identity_bridge.sql`, lalu `20261012_user_reports_fastapi.sql`,
`20261013_surveys_fastapi.sql`, `20261014_reviews_fastapi.sql`,
`20261015_owner_verification_fastapi.sql`,
`20261016_admin_report_moderation.sql`,
`20261017_admin_user_moderation.sql`, dan
`20261018_activity_logs_fastapi.sql`,
`20261019_crash_reports_fastapi.sql`, lalu
`20261020_analytics_events_fastapi.sql`. Migration crash mensyaratkan schema
runtime bigint/JSONB yang diprobe, mengganti policy tabel menjadi own-insert dan
staff-read; assertion `activity_logs` dan `crash_reports` telah lulus di PGlite
terisolasi. Semua migration tetap belum diterapkan ke production.
Ini urutan tinjauan, bukan izin untuk
menerapkannya: review lengkap dan tes terhadap schema/RLS project target tetap
wajib. Jangan jalankan migration UUID-era `20261005`/`20261006` pada Project A
bigint.

Validasi lokal tambahan: seluruh 14 migration bridge/FastAPI dari
`20261007_auth_identity_bridge.sql` sampai `20261024_admin_kost_status_fastapi.sql`
berhasil diterapkan berurutan pada PGlite dengan fixture bigint production-shaped
(termasuk baseline `activity_logs` karena tabel itu belum terbukti ada di
production). Assertion identity bridge juga lulus pada stack tersebut; assertion
favorite-count, resubmit, dan update status masing-masing lulus pada fixture
terpisah setelah seluruh 13 migration diterapkan. Ini membuktikan kompatibilitas
antar-file dan kasus ownership tersebut pada fixture, bukan bahwa migration aman
diterapkan tanpa review pada Supabase production.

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
