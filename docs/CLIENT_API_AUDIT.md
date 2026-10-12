# Audit kebutuhan API dari tiga aplikasi

Tanggal audit: 2026-10-12
Sumber: pemanggilan jaringan, repository, route handler, DTO, dan migrasi lokal yang ada di tiga folder proyek.
Status API FastAPI: health, landing settings/release, auth adapter, identitas, profil, lookup profil minimal, katalog publik, favorites, admin kost/pengguna/laporan, moderasi laporan, chat, laporan kost/pengguna, blokir user, survei, verifikasi pemilik, dan ulasan. Endpoint domain memakai RPC identity bridge dan gagal-tertutup sampai migration/RLS production diterapkan. Migration identity bridge, policy user_blocks/user_reports/surveys/reviews, serta RPC owner/report moderation lulus fixture PGlite terisolasi; belum diterapkan atau diuji dengan token user production. Realtime, snapshot dashboard, dan sebagian besar endpoint Android/Admin lain tetap belum tersedia kecuali tercantum eksplisit di `/openapi.json`.

## Ringkasan

| Klien | Kebutuhan yang ditemukan | Sumber data saat ini | Catatan migrasi |
| --- | --- | --- | --- |
| Admin-Gue | Login, profil, sesi, dashboard/statistik, pencarian, CRUD kost/pemilik/pengguna, moderasi laporan, iklan, setting, akun admin, notifikasi, audit | Login/verifikasi sesi/logout dan layar terpisah Ringkasan, Direktori Kost, Direktori Pemilik, Direktori Iklan, Laporan, Verifikasi Pemilik, serta Direktori Pengguna FastAPI memakai BFF Next; halaman lama dan mayoritas snapshot/mutasi masih melalui Laravel serta fallback `data/db.json` | Direktori kost/pemilik/iklan hanya read-only dan memakai proyeksi API/RLS. Ringkasan menghitung users/kosts/reports di bawah JWT+RLS. Mutasi role/status pengguna memerlukan migration SQL `20261017`; mutasi iklan masih menunggu verifikasi role marketing/platform/policy. Moderator kini mendarat di antrean laporan FastAPI supaya login tidak otomatis memuat snapshot legacy; layar legacy tetap tersedia. Belum production cutover |
| Landing Page | Pengaturan publik dan URL rilis APK | FastAPI `/settings` dan `/latest-release`; nilai dapat dikonfigurasi lewat `PUBLIC_CONTACT_WHATSAPP` dan `PUBLIC_APK_URL` | Seluruh tombol unduh memakai FastAPI; hanya menerima `NEXT_PUBLIC_CARIKOSTKITA_API_URL` (default domain production), tanpa alias localhost/Laravel. `.env.local` lokal sudah dikoreksi. Build lulus dan kedua endpoint production memberi 200 + CORS publik pada 12 Oktober 2026. Tidak ada deploy |
| CariKostKita Android | Auth, profil, kost, favorit, chat/pesan realtime, laporan, blokir, survei, ulasan, analytics, crash report, storage, RPC | Source lokal mengarahkan auth/profile/lookup user, direktori user admin dan mutasi role/status, favorites/chat, submit serta queue/review verifikasi pemilik, submit dan baca antrean laporan admin, moderasi laporan, block/unblock, operasi survei, eligibility ulasan, notifikasi survei, serta baca/tulis review ke FastAPI; katalog dan banyak jalur domain lain masih memakai Supabase langsung | Migrasi lokal `20261017_admin_user_moderation.sql` menyediakan RPC ter-audit untuk role/status; jalur list Android hanya memakai fallback HTTP saat route belum tersedia (404), bukan saat FastAPI memberi 503; write moderasi laporan tidak retry lewat DB legacy ketika hasil jaringan tidak diketahui. Read-only list masih mempertahankan fallback RLS saat koneksi gagal. SQL moderation belum diterapkan production, dan kompilasi Android belum terverifikasi: Android SDK tidak tersedia |

## Admin-Gue

> Koreksi hasil verifikasi 12 Oktober 2026: Next.js login (`POST /api/auth/login`),
> pemeriksaan sesi (`GET /api/auth/me`), dan logout (`POST /api/auth/logout`)
> memanggil FastAPI `/api/v1/admin/auth/*`; token sesi berada di cookie HttpOnly.
> Snapshot (`GET /api/admin/data`), statistik, dan hampir semua mutasi masih memakai Laravel
> atau `db.json` fallback. Pada aksi ber-proxy Laravel, fallback tulis lokal kini
> hanya berlaku ketika respons jelas menyatakan route tidak tersedia (404 generik);
> auth ditolak, error resource, 5xx, dan timeout tidak mengubah `db.json`.
> Operasi legacy lokal-only tetap menunggu migrasi API sebelum sumbernya dapat diganti.
> Pengecualian lokal: menu Antrean Verifikasi terpisah
> mem-proxy daftar dan keputusan pemilik ke `/api/v1/admin/owner-verifications`;
> tidak mengubah data halaman Pemilik Kost legacy. FastAPI hanya memetakan row aktif `developer` menjadi
> `super_admin`, serta menerima role `admin`/`moderator`; role UI `marketing`
> belum memiliki padanan schema terverifikasi dan tidak boleh dipercaya dari klien.
> Kini menu Pengguna · FastAPI terpisah membaca direktori lewat
> `/api/v1/admin/users` dan memutasi role/status lewat RPC audit
> `/api/v1/admin/users/{user_id}`. Menu Pengguna legacy tetap berjalan dengan
> sumber datanya sendiri sampai parity dan migration moderation production diverifikasi.
> Menu Ringkasan · FastAPI menghitung agregat terbatas melalui
> `/api/v1/admin/overview`; akun admin/developer kini membuka Ringkasan FastAPI
> secara default. Halaman Dashboard lama tetap tersedia, tetapi snapshot legacy
> baru dimuat saat halaman legacy dibuka. Moderator/marketing tetap memakai
> tampilan lama sesuai role/menu yang sudah tersedia.
> Menu Kost · FastAPI dan Pemilik · FastAPI membaca `/api/v1/admin/kosts`
> serta filter `role=owner` pada `/api/v1/admin/users`; kedua halaman read-only.
> Menu Iklan · FastAPI membaca `/api/v1/admin/ads` dengan proyeksi dasar dan
> tidak memutasi tayangan/counter.
> Pencarian global kini memakai `/api/v1/admin/search` untuk kost, pengguna/
> pemilik, dan laporan dengan token admin + RLS; pencarian lokal dipertahankan
> sebagai fallback yang diberi status eksplisit bila FastAPI gagal.

### Authentication dan sesi

- `GET /api/auth/me`, `POST /api/auth/login`, `POST /api/auth/logout` — endpoint Next.js yang dipakai UI dan memanggil FastAPI `/api/v1/admin/auth/*`; token disimpan di cookie HttpOnly.
- Ubah password kini diproxy BFF ke `POST /api/v1/admin/auth/password`, memverifikasi kredensial lama ke Supabase Auth, memperbarui password akun aktif, dan membersihkan sesi verifikasi sementara. Tidak memakai hash admin lokal.
- Logout normal memakai scope `local` agar refresh token perangkat lain tetap aktif. Aksi keluar perangkat lain memakai `POST /api/v1/admin/auth/sessions/revoke-others` (scope `others`) dan tidak mencabut refresh token panel ini. JWT access token yang sudah diterbitkan tetap berlaku sampai waktu kedaluwarsa. Daftar/perangkat individual tidak ditampilkan karena public Auth API tidak menyediakan metadata sesi tepercaya; route sesi db.json lama tidak dipakai.

FastAPI perlu autentikasi Supabase Auth dan pemeriksaan role dari sumber tepercaya. Role UI yang sekarang dipakai: `super_admin`, `admin`, `moderator`, `marketing`; migrasi Android yang tersedia menggunakan `developer`, `admin`, `moderator`, `owner`, `user`. Pemetaan role belum didefinisikan dan `marketing` belum terbukti didukung schema.

### Endpoint admin yang dipakai route handler

- `GET /api/admin/data`, `GET /api/admin/stats?period=...`, `GET /api/admin/sessions`.
- Menu Analitik FastAPI (super admin/admin): BFF `GET
  /api/admin/fastapi-analytics?days=30` mem-proxy agregat
  `GET /api/v1/admin/analytics/funnel` dan `/crashes` memakai JWT admin/developer
  aktif (moderator ditolak) dan RLS; hanya
  hitungan event allowlist dan jumlah crash, tetap dibatasi RLS. Layar ini
  terpisah dari statistik lama (pertumbuhan, lokasi, performa iklan) dan tidak
  mengklaim conversion funnel atau pengguna unik. Menu statistik legacy tetap
  tersedia sampai parity data dan policy RLS production diverifikasi.
- Menu Ringkasan · FastAPI: `GET /api/v1/admin/overview`; hanya head-count
  tabel users/kosts/reports menggunakan token admin/developer aktif dan RLS
  (moderator ditolak). Belum menggantikan
  endpoint statistik periodik atau dashboard legacy.
- Menu Pengguna · FastAPI (menu terpisah): `GET /api/v1/admin/users` dengan
  filter bounded dan `PATCH /api/v1/admin/users/{user_id}` untuk perubahan
  status/role ter-audit; aksi role hanya super admin. Endpoint patch memerlukan
  migration `20261017_admin_user_moderation.sql`.
- Antrean verifikasi (menu terpisah, belum production-ready):
  `GET /api/v1/admin/owner-verifications?status=PENDING&page=1&page_size=20` dan
  `PATCH /api/v1/admin/owner-verifications/{application_id}` dengan keputusan
  tepercaya; bergantung pada migration `20261015_owner_verification_fastapi.sql`.
- `GET /api/admin/global-search?q=...`, `GET /api/admin/search?q=...`.
- Kost: `POST /kosts`, `PATCH /kosts/{id}`, `DELETE /kosts/{id}`, `POST /kosts/{id}/status`, `/archive`, `/restore`, `DELETE /kosts/{id}/permanent`, `POST /kosts/bulk`.
- Pemilik: `PATCH /owners/{id}`, `DELETE /owners/{id}`, `POST /owners/{id}/action`, `/archive`, `/restore`, `DELETE|POST /owners/{id}/permanent`, `POST /owners/bulk`.
- Pengguna: `PATCH /users/{id}`, `DELETE /users/{id}`, `POST /users/{id}/status`, `/archive`, `/restore`, `DELETE|POST /users/{id}/permanent`, `POST /users/bulk`.
- Moderasi: `PATCH /reports/{id}`.
  FastAPI sekarang memiliki keputusan laporan terpisah pada
  `PATCH /api/v1/admin/reports/{report_id}`; menu Laporan · FastAPI baru memakai
  endpoint list/review ini tanpa mengganti laporan legacy. Android juga
  memanggil FastAPI lebih dulu dan mempertahankan write status-only berbasis
  RLS sebagai fallback kompatibilitas.
- Android memutasi role/status pengguna melalui `PATCH /api/v1/admin/users/{user_id}`;
  `admin_moderate_user` menurunkan actor dari identity bridge dan menulis audit.
  Super admin saja dapat mengubah role `user`/`moderator`; staff biasa hanya
  dapat mengubah status akun non-staff. Direct-write Android dipakai hanya jika
  route belum tersedia (404), bukan saat migration/API gagal (503), auth gagal,
  atau jaringan putus. Migration `20261017_admin_user_moderation.sql` masih
  lokal dan perlu fixture/RLS verification sebelum production.
- Iklan: `POST /ads`, `PATCH|DELETE /ads/{id}`, `POST /ads/{id}/toggle`, `/archive`, `/restore`, `DELETE /ads/{id}/permanent`.
- Pengaturan: `POST /settings/password` dan `GET|PATCH /settings/profile` memakai FastAPI/Supabase; Email login read-only. Profile fallback ke db.json hanya saat route profile/avatar tidak ditemukan (404); akun yang belum tertaut atau error DB tidak jatuh ke fallback. Upload avatar fail-closed karena proyek Auth dan Storage berbeda dan bucket target belum ada. `PATCH /settings/notifications` dan `PATCH /settings/system` masih legacy/local.
- Admin: `GET|POST /admins`, `PATCH|DELETE /admins/{id}`.
- Notifikasi: `POST /notifications/read`, `/notifications/read-all`.

Panel Kost Admin Android kini mengirim perubahan availability ke
`PATCH /api/v1/admin/kosts/{kost_id}/status`. Aksi UI tetap dibatasi ke
developer/super-admin dan allowlist `TERSEDIA`/`PENUH`; FastAPI mengizinkan role
developer/admin, sementara RPC memvalidasi lagi role, menurunkan actor dari
identity bridge, dan menyimpan audit status sebelum/sesudah atomik.
`20261024_admin_kost_status_fastapi.sql` beserta assertion lulus pada stack
PGlite berisi 14 migration bridge/FastAPI. Android mempertahankan write lama
hanya untuk respons 404 (route belum tersedia), bukan untuk error auth, jaringan,
atau database. Kompilasi Android tetap belum terverifikasi karena Android SDK
tidak tersedia; migration belum diterapkan ke production.

Verifikasi source menunjukkan notifikasi Admin-Gue bukan row dari tabel
`notifications`: `loadAll()` membangun event dari snapshot pemilik, laporan,
kost, dan iklan lalu menyimpan read-state pada `db.readNotifications` lokal.
Probe PostgREST terbaru dengan JWT anon tidak melihat row/key pada tabel
`platform_settings`; tabel `notifications` yang terverifikasi hanya punya
`id,user_id,title,message,is_read,created_at`, tanpa relasi sumber event/target
menu. Karena policy RLS dan kontrak penandaan read event Admin belum dibuktikan,
kedua fitur ini belum aman diarahkan ke tabel tersebut atau diproksi sebagai
fitur FastAPI seolah parity sudah tercapai.

Saat ini route admin memuat data lewat `/admin/bff/load-all` dan jika gagal menggunakan `db.json`. Sebagian mutasi juga jatuh kembali ke file JSON setelah proxy Laravel gagal. Ini membuat dashboard tampak berfungsi walau API/database tidak tersambung, dan tidak bisa dijadikan perilaku produksi.

### API publik yang dipakai dalam proyek Admin

- `GET /api/public/ads?platform=website|android`
- `POST /api/public/ads/{id}/event` dengan event impression/click
- `GET /api/public/settings`
- `GET /api/public/kosts`
- `POST /api/public/owners/register`
- `GET /api/public/owners/{id}/eligibility`
- `POST /api/public/owners/{id}/kosts`
- `POST /api/public/reports`

Route ini sekarang membaca/menulis `db.json`, bukan FastAPI/Supabase.
Event impression/click saat ini menambah bucket harian di `db.json` melalui
endpoint publik tanpa autentikasi. Probe schema hanya mengonfirmasi kolom
counter agregat `advertisements.impressions/clicks`; kolom `ad_analytics` dan
policy/RPC event belum diketahui (proyeksi kandidat ditolak PostgREST). Jangan
menggantinya dengan anonymous PATCH counter: perlu kontrak event yang benar,
validasi iklan aktif/platform di server, atomic increment, dan perlindungan
spam sebelum mutasi tracking dipindahkan. API katalog iklan publik juga belum
dipindah karena schema terverifikasi tidak menyediakan field `platform` dan
`position` yang dibutuhkan untuk targeting lama.

FastAPI menyediakan `GET /api/v1/admin/reports` dan
`PATCH /api/v1/admin/reports/{report_id}`; Admin-Gue sudah menggunakannya pada
menu terpisah **Laporan · FastAPI** melalui BFF `fastapi-reports`. Menu itu
menampilkan proyeksi yang tersedia pada schema (`reason`, `description`, nama
kost/pelapor, status, dan catatan moderasi terbaru) serta menyimpan keputusan
melalui RPC audit. Antrian menggunakan pagination API 100 item per halaman dan
kontrol halaman; jika kontrak pagination salah atau request gagal, error
ditampilkan dan tidak dialihkan ke snapshot legacy. Ia tidak menggantikan menu **Laporan Kost** legacy yang
memerlukan bukti, timeline, dan field tindakan lebih kaya daripada schema
reports terverifikasi. Tidak ada fallback otomatis dari menu FastAPI ke
db.json/Laravel ketika request API gagal; menu legacy tetap tersedia terpisah.
Migration moderasi belum diterapkan atau diuji dengan akun production, sehingga
menu baru belum dinyatakan siap cutover production.

## Landing Page

- `GET {NEXT_PUBLIC_CARIKOSTKITA_API_URL}/settings`; membaca `data.contact_whatsapp`.
- `GET {NEXT_PUBLIC_CARIKOSTKITA_API_URL}/latest-release`; membaca `data.apk_url`.
- Seluruh tautan unduh (termasuk tombol reusable) mengikuti nilai rilis API. Jika salah satu request gagal, nilai default tombol APK/WhatsApp tetap berfungsi; kegagalan satu endpoint tidak meniadakan hasil endpoint yang lain.
- Verifikasi ulang 12 Oktober 2026 pada `carikostkitafastapi.vercel.app`: `/health`, `/settings`, dan `/latest-release` merespons HTTP 200; payload publik hanya memuat `contact_whatsapp` dan `apk_url` sesuai kontrak. Preflight `OPTIONS` untuk kedua endpoint konfigurasi merespons 204 dengan `Access-Control-Allow-Origin: *` dan `GET, OPTIONS`. `npm run build` Landing Page dan Admin-Gue lulus pada workspace saat ini. Tidak ada deployment baru.

Tidak ditemukan kebutuhan API untuk konten statis lainnya. API perlu menyediakan konfigurasi publik yang aman (tanpa rahasia/admin fields) dan release aktif, atau klien harus tetap memakai fallback dengan status yang jelas.

## Aplikasi Android

### Auth

- Password sign-in, signup, sign-out, refresh token.
- Google ID token sign-in dan OAuth authorize/deep-link callback.
- Baca identitas auth, recovery password, verifikasi password lama, update password.
- Profil `users`: baca/buat/update sendiri; daftar user dan hapus akun oleh staff/admin.
- Endpoint/flow yang setara perlu mempertahankan format token dan callback agar token yang sudah tersimpan dapat dimigrasikan dengan aman.

Source Android yang diperiksa pada 12 Oktober 2026 sudah mengirim password
login, signup, Google ID-token login, refresh, recovery, verifikasi password
lama, update password, validasi user OAuth, dan logout ke
`FastApiAuthService`/FastAPI. OAuth browser memakai authorize URL FastAPI lalu
callback menyimpan token ke `SessionManager`; callback mengambil identitas dari
JWT lalu mencoba mengambil metadata lewat `/api/v1/auth/user` sebelum memuat
profil (kegagalan metadata tidak menggagalkan callback bila UID JWT tersedia).
Tidak ditemukan pemanggilan auth GoTrue langsung pada `UserRepository` atau
`SessionManager`; namun callback/profile tetap membutuhkan identity bridge
production untuk menghubungkan Auth UUID ke `users.id` bigint. Ini audit source,
bukan uji end-to-end terhadap provider/akun production; fallback data profil
legacy tetap dipertahankan hanya pada status yang tercantum di bawah.

Sinkronisasi profil Android saat aplikasi dibuka (`refreshCurrentUser`) kini
mencoba `GET /api/v1/me/profile` terlebih dahulu. Proyeksi profil membawa
`is_active`, role, status verifikasi, dan `catatan_revisi`; identitas diturunkan
dari token. Untuk kompatibilitas sebelum route tersedia, hanya HTTP 404 yang
memakai read profil lama dengan JWT pengguna dan RLS; 401/403, 409, 5xx, dan
error jaringan tidak jatuh ke fallback. Pada login/signup, `loadOrCreateMyProfile`
membaca profil FastAPI lalu hanya mencoba provisioning FastAPI bila read
mengembalikan 404; ia tidak melakukan query legacy langsung. Probe schema
produksi read-only mengonfirmasi `catatan_revisi`; field legacy
`pengajuan_catatan` tidak ada. Jalur ini belum terverifikasi dengan akun
production dan tetap bergantung pada identity bridge.

### Data dan operasi domain

- `users`: profil, pengajuan/verifikasi pemilik, status aktif/role, dokumen verifikasi.
- `kosts`: katalog publik, filter/pencarian/detail, CRUD pemilik, moderasi, arsip/status, pengajuan ulang.
- `favorites`: list/add/remove; statistik jumlah favorit kost pemilik.
- `chats`, `messages`: daftar/buat percakapan, kirim pesan, tandai terbaca, update ringkasan/unread.
- `reports`: kirim laporan kost dan moderasi status/tindakan.
- `activity_logs`: buat dan baca log aktivitas.
- `user_blocks`, `user_reports`: block/unblock, cek relasi blokir, laporkan pengguna.
- `survey_requests`: buat, list, detail, ubah jadwal/status; operasi klien kini melalui FastAPI dan transisi status dibatasi trigger SQL.
- `reviews`: list, cek eligibility berdasarkan survei selesai, buat/update review; rating kost dihitung trigger.
- `app_events`, `crash_reports`: kirim analytics/crash; staff dapat membaca agregat.

Background notification Android kini membaca status verifikasi akun dari
`GET /api/v1/me/profile`; pada deployment lama, direct-read hanya dicoba jika
response membuktikan route FastAPI belum ada, dan memakai bigint hasil
`current_app_user_id()` melalui JWT. Profil tidak ditemukan, identity bridge,
auth, server, dan network error tidak dialihkan ke query lama. Polling chat,
status listing pemilik kini membaca `GET /api/v1/me/owner-kosts` dengan owner
ID server-derived, RLS, dan pagination; direct PostgREST hanya fallback 404
generik dengan ID bigint dari bridge. Notifikasi pesan kini membaca
`GET /api/v1/me/unread-messages`, yang menghitung pesan belum dibaca dari
peserta lain memakai ID bridge + RLS dan menyertakan preview terbaru; query
PostgREST lama hanya dipakai bila route baru memberi 404 generik. Status
availability notifikasi kost favorit kini memakai `GET /api/v1/favorites/availability`;
endpoint hanya mengembalikan true untuk kost visible yang approved dan
`TERSEDIA`, tanpa mengandalkan `kamar_tersedia` yang tidak ada di schema.
Assertion PGlite menguji batas favorite user dan penyaringan kost pending di
bawah policy lokal. Fallback legacy dipertahankan untuk deployment lama dan
hanya memperoleh ID numerik melalui RPC identity bridge saat route memberi
404 generik. Assertion
PGlite memastikan preview/count peserta tidak menyertakan pesan unread dari
percakapan pihak lain. Polling ketersediaan kamar masih menggunakan PostgREST
langsung; proyeksi/status
legacy-nya belum cocok atau belum terverifikasi untuk migrasi dan tetap menjadi
gap.

Jumlah favorit pada kost pemilik kini dipindahkan ke
`GET /api/v1/me/owner-stats/favorites`; endpoint tidak menerima owner ID dan
memanggil RPC yang mengambil `current_app_user_id()` serta memeriksa role
`owner`. Migration `20261021_owner_favorite_count_fastapi.sql` memperbaiki RPC
UUID-era agar menghitung memakai relasi bigint yang telah diverifikasi; Android
menggunakan FastAPI dan hanya memakai RPC kompatibilitas bila endpoint memberi
404. Assertion SQL menutup uji isolasi owner/non-owner dan berhasil dijalankan
bersama identity bridge pada PGlite terisolasi; migration belum
diterapkan/diverifikasi di Supabase production. Tidak ada cutover production
yang diklaim.

Pengajuan ulang kost Android kini menggunakan
`POST /api/v1/me/owner-kosts/{kost_id}/resubmit`. Route menerima ID bigint,
menurunkan owner dari bearer token, dan hanya mengizinkan transisi
`REJECTED`/`REVISION_REQUIRED` ke `PENDING` lewat RPC. Fallback RPC UUID lama
hanya dijalankan saat route mengembalikan 404. Migration dan assertion pada
`20261022_owner_kost_resubmit_fastapi.sql` lulus PGlite bersama identity
bridge. Production migration/policy belum diterapkan atau diuji sehingga
cutover tetap ditahan.

Tombol ketersediaan kost pada panel pemilik Android kini menggunakan
`PATCH /api/v1/me/owner-kosts/{kost_id}/status` dengan allowlist `TERSEDIA`/
`PENUH`. Route memanggil RPC yang mengikat update ke owner aktif dan hanya kost
miliknya; write PostgREST lama menjadi fallback khusus 404. Migration dan
assertion status/ownership/role lulus PGlite bersama identity bridge; migration
dan policy production belum diverifikasi sehingga cutover tetap ditahan.

Audit source 12 Oktober 2026 memperjelas batas migrasi katalog: `KostRepository`
masih membaca daftar/filter (`getAllActiveKost`/`filterKost`), detail
(`getKostDetail`), serta data kost untuk layar Favorit langsung melalui
`SupabaseDbService`/PostgREST. `FastApiFavoriteService` sudah menjadi jalur
utama untuk list/add/remove favorit, tetapi hasil list ID masih diperkaya
dengan query kost langsung. FastAPI `GET /api/v1/kost` menggunakan schema
runtime (`name`, `address`, `province`, `city`, `district`) sementara DTO
Android menunggu nama legacy (`nama_kost`, `alamat`, `provinsi`, `kota`,
`kecamatan`) dan harga `harga` tidak tersedia pada schema `kosts` yang diaudit.
Karena itu katalog Android belum cutover: adapter field saja tidak dapat
menghasilkan fitur harga yang benar. Tidak boleh mengisi harga palsu dari nol;
langkah lanjutan harus menyepakati sumber/model harga (misalnya relasi kamar)
dan menguji tampilan serta filter terhadap data/RLS nyata sebelum mengganti
PostgREST. SDK Android lokal juga belum tersedia (`D:\\AndroidSDK` tidak ada),
jadi kompilasi APK belum dapat diverifikasi di workspace ini.

Analytics Android kini mengirim event melalui `POST /api/v1/analytics/events`;
route hanya menerima event allowlist dan menurunkan `user_id` bigint dari
identity bridge pada bearer token. Probe baca-saja menerima filter integer dan
menolak UUID pada `app_events.user_id`, sehingga UUID Auth tidak boleh ditulis
ke kolom tersebut. Fallback direct PostgREST hanya dicoba pada HTTP 404 dan
meminta `current_app_user_id()` melalui JWT lebih dulu; fallback berhenti bila
mapping tidak tersedia. Probe menerima proyeksi
`app_events(id,user_id,event,kost_id,created_at)` tanpa membaca baris. Kebijakan
insert production belum diuji. Migration `20261020_analytics_events_fastapi.sql`
dan assertion guest/authenticated/admin/moderator telah lulus pada fixture
PGlite lokal. Migration belum diterapkan atau diuji pada Supabase production.
CrashReporter Android kini mencoba
`POST /api/v1/me/crash-reports` untuk sesi aktif; backend memetakan ke kolom
runtime dan menurunkan `user_id` bigint dari identity bridge. Direct PostgREST
dipertahankan hanya untuk crash saat logout atau ketika route FastAPI 404;
401/403/409/5xx/jaringan tidak memicu fallback dan file lokal tidak dihapus.
Migration `20261019_crash_reports_fastapi.sql` menutup anon insert dan hanya
memberi baca ke staf; migration dan assertion lulus pada fixture PGlite
terisolasi, tetapi belum diterapkan atau diuji pada policy production.
Kartu jumlah crash admin kini membaca agregat melalui
`GET /api/v1/admin/analytics/crashes?days=7` dengan JWT staf + RLS; response
hanya memuat count, bukan pesan atau stack trace. Query PostgREST read-only
mengonfirmasi kolom `id,created_at`; policy count production belum diuji.
Funnel admin kini memakai `GET /api/v1/admin/analytics/funnel?days=30` dan
fallback RPC lama hanya saat route FastAPI belum tersedia (404). `owner_kost_stats`
tetap menggunakan RPC lama karena proyeksi harga/nama/ownership kost belum
terverifikasi cocok dengan schema produksi.
- RPC: `owner_favorite_count`, `admin_delete_user`, `delete_my_account`, `owner_kost_stats`, `resubmit_kost`. `admin_funnel` hanya dipanggil sebagai compatibility fallback jika endpoint FastAPI 404.

Verifikasi source RPC `owner_favorite_count()` pada migration
`20261005_security_hardening.sql` menunjukkan fungsi `SECURITY DEFINER`
menghitung favorit dengan membandingkan `kosts.owner_id::text` langsung ke
`auth.uid()::text`. Kontrak ini tidak kompatibel secara terbukti dengan model
identity bridge saat ini, yang memetakan UUID Auth ke `users.id` bigint dan
menyimpan ownership listing pada ID aplikasi. Jangan membungkus atau
menggantikan RPC tersebut lewat FastAPI sampai tipe/semantik `owner_id`, definisi
RPC production, dan aturan ownership diverifikasi; statistik favorit pemilik
masih merupakan gap migrasi, bukan endpoint yang aman untuk diproksi.

Pengajuan verifikasi pemilik Android kini memanggil
`POST /api/v1/me/owner-verification`; ID/role/status tidak diterima dari klien.
Pendaftaran yang sekaligus meminta role pemilik kini memakai endpoint yang
sama dan RPC atomik untuk status + antrean aplikasi. Update `users` lama hanya
dicoba jika route memberi 404 pada deployment lama; kegagalan validasi, auth,
RLS, atau migration tidak jatuh kembali ke direct write.
Antrean staf dan keputusan Android juga memakai
`GET /api/v1/admin/owner-verifications` dan
`PATCH /api/v1/admin/owner-verifications/{application_id}`; Android menyimpan
pemetaan application ID yang dikembalikan server dan tidak memakai ID pengguna
untuk RPC review.
Migration `20261015_owner_verification_fastapi.sql` menyimpan catatan aplikasi
di tabel terpisah dengan pembacaan terbatas ke pemilik/staf dan RPC yang
memeriksa status/role di bawah lock. Guard users hanya mengizinkan perubahan
status melalui RPC; percobaan client-set GUC tidak melewati guard. Fixture SQL
lulus PGlite, tetapi migration belum diterapkan ke Supabase production dan
build Android belum bisa dijalankan tanpa SDK.

Log aktivitas Android kini memakai `POST /api/v1/me/activity-logs`; user ID
diambil server dari bearer token, bukan body klien. Admin Android membaca
`GET /api/v1/admin/activity-logs` dengan autentikasi staf dan RLS. Repository
mempertahankan direct Supabase hanya saat FastAPI mengembalikan 404 (route
belum ada di deployment lama), dan fallback insert terlebih dahulu meminta
`current_app_user_id()` melalui JWT untuk memperoleh bigint; UUID/hash lokal
tidak pernah dipakai sebagai `activity_logs.user_id`. Error auth, RLS, 5xx,
atau jaringan tidak memicu fallback. Build Android masih belum terverifikasi
karena SDK tidak tersedia di lingkungan ini.
Namun probe PostgREST read-only pada konfigurasi database aktif mengembalikan
`PGRST205` untuk proyeksi kolom `activity_logs`; keberadaan tabel/publikasi
schema dan policy production belum terbukti. Migration lokal
`20261018_activity_logs_fastapi.sql` sekarang menambahkan tabel bigint dan
policy identity-bridge; migration dan assertion insert/read lulus pada fixture
PGlite terisolasi, tetapi production migration/policy belum diverifikasi.
Admin-Gue kini memiliki menu **Audit Log · FastAPI** khusus super admin yang
membaca endpoint terpaginasikan tanpa fallback otomatis ke `db.json`; identitas
ditampilkan memakai ID profil tepercaya, bukan label aktor bebas dari request.
Menu Audit Log legacy dan sumber log Android tetap tersedia terpisah. Menu baru
belum dinyatakan production-ready sampai migration diterapkan dan operasi
insert/read diuji dengan sesi nyata.

### Storage dan realtime

- Bucket `kost-images`, `user-avatars`, dan `verification-docs` tidak ditemukan
  pada proyek Storage terkonfigurasi. Upload avatar memakai `POST
  /api/v1/me/avatar`, tetapi fail-closed dengan `STORAGE_AUTH_PROJECT_MISMATCH`
  karena proyek Auth/DB berbeda dari Storage. Android masih memiliki direct
  Storage fallback hanya jika FastAPI mengembalikan 404; mismatch 503 tidak
  diturunkan menjadi fallback. Upload listing kost dan dokumen verifikasi tetap
  memakai Supabase langsung sampai proyek/bucket/policy diputuskan operator.
- Realtime WebSocket untuk perubahan `messages` dan `chats`; FastAPI/Vercel belum punya pengganti realtime. Polling REST bukan pengganti yang transparan.

FastAPI kini memiliki endpoint baca/tulis chat dan Android memakai REST untuk
list/detail/create chat, list/send pesan, serta mark-read. Polling menggantikan
Realtime sementara; pencarian percakapan berdasarkan kost kini mengirim filter
`kost_id` ke FastAPI agar pencarian tetap pada hasil RLS server tanpa memuat
semua percakapan. Unread count tidak dipalsukan karena kolom tersebut tidak
ada pada schema produksi yang diperiksa. Endpoint ini masih menunggu penerapan
migration identity bridge dan validasi RLS production; klien tidak boleh
dianggap siap cutover sebelum tes dengan akun pencari/pemilik berhasil.

Pengiriman laporan kost Android kini memakai `POST /api/v1/reports`, memetakan
kategori/deskripsi lama ke `reason`/`description`, dan tidak lagi mengirim ID
pelapor dari klien. Skema reports produksi tidak memiliki `owner_id` atau
`tindakan_admin`. Antrean dan moderasi Android memakai
`GET|PATCH /api/v1/admin/reports`; fallback HTTP hanya untuk 404 (route belum
tersedia), bukan 401/403/409/422/5xx. Antrean baca juga mempertahankan fallback
RLS saat jaringan gagal. Jika koneksi terputus saat moderasi, klien menampilkan
error dan tidak mengulang mutasi lewat jalur kedua karena hasil request pertama
tidak diketahui. Fallback legacy tetap ada untuk kompatibilitas deployment;
cutover menunggu migration moderasi serta verifikasi RLS production.

Laporan pengguna Android kini diarahkan ke
`POST /api/v1/me/user-reports/{chat_id}`. Backend menurunkan identitas pelapor,
memastikan target adalah peserta lain di chat tersebut, lalu menyimpan hanya
kolom yang tersedia (`reporter_id`, `reported_user_id`, `reason`, `details`).
Migration `20261012_user_reports_fastapi.sql` menambahkan RLS untuk pasangan
yang memiliki chat; migration belum diterapkan, sehingga route belum siap
cutover production.

Operasi survei, pemeriksaan eligibility ulasan, dan polling notifikasi survei
Android kini melalui `/api/v1/surveys`; IDs participant tidak lagi dikirim
sebagai UUID. Baca/tulis ulasan juga kini memakai `/api/v1/reviews`; mutation
menurunkan user dan nama dari token/profil serta ditolak tanpa survei selesai.
Schema produksi belum memiliki kolom jadwal survei dan komentar/nama review,
sehingga migration aditif `20261013_surveys_fastapi.sql` dan
`20261014_reviews_fastapi.sql` harus diterapkan sebelum API dipakai di produksi.
Fixture PGlite lulus; belum ada verifikasi sesi nyata.

### API eksternal yang bukan backend proyek

- API wilayah Indonesia (provinsi/kota/kecamatan/kelurahan) dan Nominatim/OpenStreetMap geocoding dipanggil langsung dari Android. Tidak termasuk endpoint bisnis FastAPI kecuali diputuskan perlu proxy/cache.

## Ketidakcocokan data yang perlu adapter

- UI Admin memakai nama field camelCase dan entitas dashboard sendiri (`name`, `area`, `price`, `rooms`, `photo`); Android/Supabase memakai snake_case (`nama_kost`, `alamat`, `harga`, `total_kamar`, `thumbnail_url`, dll.).
- Admin mengharapkan snapshot penuh `data` setelah mutasi; Android memakai DTO/response per resource.
- Struktur Admin mencakup iklan, setting sistem, release APK, sesi, notifikasi, audit dan role marketing; tabel/policy Supabase untuk semua ini belum ditemukan di dua migrasi Android yang diperiksa.
- Beberapa nama table pada Android muncul di migrasi (`users`, `kosts`, `chats`, `messages`, `reports`, `activity_logs`, `favorites`, dan fitur industri), tetapi definisi schema dasar produksi tidak ada di repo ini. Migrasi lokal bukan bukti bahwa migrasi sudah diterapkan pada Supabase production.
- Pemeriksaan read-only mengonfirmasi `kosts` memakai `name`, `address`, `description`, `province`, `city`, `district`, dan `facilities`; kolom harga tidak ada di `kosts`. Tabel `rooms.price` ada, tetapi query anon tidak melihat baris dan semantik `rooms.status` belum diketahui. Karena itu proyeksi harga per-kost dan filter harga Android belum dapat diverifikasi, sehingga katalog belum dipindahkan ke DTO Android.
- Probe lokal 12 Oktober 2026 mengonfirmasi `SUPABASE_DB_KEY` FastAPI adalah role anon (hanya klaim role yang dicetak; key tidak ditampilkan). Kolom proyeksi rooms/kost_images diterima, tetapi RLS tetap memperlihatkan `*/0`; katalog FastAPI Android masih ditahan agar tidak mengarang harga nol atau menyimpulkan tabel kosong. Ini juga menegaskan route harus terus mengandalkan RLS anon, bukan mengganti key dengan service-role untuk memperoleh data.
- Anon read-only count untuk tabel `kosts` menghasilkan nol baris yang terlihat (ini bisa berarti tabel kosong **atau** RLS menyembunyikan semua baris; bukan bukti tidak ada data). API katalog sudah diuji dan mengembalikan respons kosong yang valid, tetapi belum membuktikan listing production dapat dibaca.

## Urutan implementasi yang disarankan

1. Bekukan kontrak: DTO/response, pagination/filter, role mapping, dan error format.
2. Tambahkan adapter Supabase per request yang meneruskan access token pengguna; jangan memakai service-role untuk melewati RLS.
3. Implementasikan Auth/profile dan katalog kost/favorit terlebih dahulu, lalu integrasikan Android.
4. Implementasikan chat/report/survey/review/storage beserta aturan realtime dan RPC.
5. Tambahkan tabel dan policy yang belum ada untuk admin, iklan, settings, release, notifikasi, dan audit; kemudian pindahkan Admin-Gue dan Landing Page.
6. Hapus fallback `db.json` dan koneksi langsung klien hanya setelah parity, keamanan RLS, dan regresi tiap fitur diverifikasi.

## Kriteria “migrasi selesai”

- Setiap route/service di inventaris ini memiliki endpoint FastAPI yang terdokumentasi dan implementasi nyata.
- Klien memakai `API_BASE_URL` FastAPI; tidak ada URL Laravel lama atau akses Supabase langsung yang tersisa kecuali eksternal yang disetujui.
- Role, ownership, RLS, rate-limit, upload privacy, realtime, dan penghapusan akun diuji.
- Tidak ada fallback ke data seed/local JSON pada production.
- Semua route utama Android, Admin, dan Landing diuji terhadap deployment produksi dan dapat di-rollback.
