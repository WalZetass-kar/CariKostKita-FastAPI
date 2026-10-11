# Audit kebutuhan API dari tiga aplikasi

Tanggal audit: 2026-10-12
Sumber: pemanggilan jaringan, repository, route handler, DTO, dan migrasi lokal yang ada di tiga folder proyek.
Status API FastAPI: health, landing settings/release, auth adapter, identitas, profil sendiri (read/provision/update), katalog kost publik, favorites, dan admin kost/pengguna read-only. Rute chat tampil di OpenAPI, tetapi request terautentikasi sengaja gagal-tertutup dengan `503 IDENTITY_MAPPING_REQUIRED`: ID tabel domain production numerik, tidak sejenis dengan UUID Supabase Auth. Jangan sambungkan klien chat sampai mapping dan RLS production diperbaiki serta diuji. Mutasi chat, realtime, serta fitur lain tetap belum tersedia kecuali tercantum eksplisit di `/openapi.json`.

## Ringkasan

| Klien | Kebutuhan yang ditemukan | Sumber data saat ini | Catatan migrasi |
| --- | --- | --- | --- |
| Admin-Gue | Login, profil, sesi, dashboard/statistik, pencarian, CRUD kost/pemilik/pengguna, moderasi laporan, iklan, setting, akun admin, notifikasi, audit | Source masih Laravel API dan fallback `data/db.json`; FastAPI menyediakan adapter auth serta baca kost/pengguna, belum dipakai source | Endpoint baca moderasi tersedia sebagai fase awal; BFF/data lain, mutasi, role mapping dan seluruh operasi admin masih perlu parity; jangan hapus fallback sebelum verifikasi |
| Landing Page | Pengaturan publik dan URL rilis APK | FastAPI `/settings` dan `/latest-release`; nilai dapat dikonfigurasi lewat `PUBLIC_CONTACT_WHATSAPP` dan `PUBLIC_APK_URL` | Sudah terhubung pada source; verifikasi build/deploy landing tetap diperlukan |
| CariKostKita Android | Auth, profil, kost, favorit, chat/pesan realtime, laporan, blokir, survei, ulasan, analytics, crash report, storage, RPC | Perubahan source Auth/profile/favorites masih lokal dan belum dirilis. Backend FastAPI memvalidasi Auth UUID, tetapi ID domain production numerik; request domain ber-token belum interoperabel. Chat masih memakai PostgREST langsung dan API chat fail-closed | Perubahan klien belum dipush/dirilis; Android build belum dapat diverifikasi karena SDK tidak terpasang; mapping ID dan RLS perlu diperbaiki sebelum integrasi |

## Admin-Gue

### Authentication dan sesi

- `POST /auth/login` — login dengan identifier/password; saat ini menunjuk ke Laravel.
- `GET /user` — validasi token sesi; saat ini menunjuk ke Laravel.
- `POST /auth/logout` — logout/invalidate token; saat ini menunjuk ke Laravel.
- `GET /api/auth/me`, `POST /api/auth/login`, `POST /api/auth/logout` — endpoint Next.js yang dipakai UI.
- `GET /api/admin/sessions`, `DELETE /api/admin/sessions/{id}`, `POST /api/admin/sessions/revoke-others`.

FastAPI perlu autentikasi Supabase Auth dan pemeriksaan role dari sumber tepercaya. Role UI yang sekarang dipakai: `super_admin`, `admin`, `moderator`, `marketing`; migrasi Android yang tersedia menggunakan `developer`, `admin`, `moderator`, `owner`, `user`. Pemetaan role belum didefinisikan dan `marketing` belum terbukti didukung schema.

### Endpoint admin yang dipakai route handler

- `GET /api/admin/data`, `GET /api/admin/stats?period=...`, `GET /api/admin/sessions`.
- `GET /api/admin/global-search?q=...`, `GET /api/admin/search?q=...`.
- Kost: `POST /kosts`, `PATCH /kosts/{id}`, `DELETE /kosts/{id}`, `POST /kosts/{id}/status`, `/archive`, `/restore`, `DELETE /kosts/{id}/permanent`, `POST /kosts/bulk`.
- Pemilik: `PATCH /owners/{id}`, `DELETE /owners/{id}`, `POST /owners/{id}/action`, `/archive`, `/restore`, `DELETE|POST /owners/{id}/permanent`, `POST /owners/bulk`.
- Pengguna: `PATCH /users/{id}`, `DELETE /users/{id}`, `POST /users/{id}/status`, `/archive`, `/restore`, `DELETE|POST /users/{id}/permanent`, `POST /users/bulk`.
- Moderasi: `PATCH /reports/{id}`.
- Iklan: `POST /ads`, `PATCH|DELETE /ads/{id}`, `POST /ads/{id}/toggle`, `/archive`, `/restore`, `DELETE /ads/{id}/permanent`.
- Pengaturan: `PATCH /settings/profile`, `POST /settings/password`, `PATCH /settings/notifications`, `PATCH /settings/system`.
- Admin: `GET|POST /admins`, `PATCH|DELETE /admins/{id}`.
- Notifikasi: `POST /notifications/read`, `/notifications/read-all`.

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

## Landing Page

- `GET {NEXT_PUBLIC_API_URL}/settings`; membaca `data.contact_whatsapp`.
- `GET {NEXT_PUBLIC_API_URL}/latest-release`; membaca `data.apk_url`.
- Jika gagal, halaman memakai URL APK dan nomor WhatsApp hardcoded.

Tidak ditemukan kebutuhan API untuk konten statis lainnya. API perlu menyediakan konfigurasi publik yang aman (tanpa rahasia/admin fields) dan release aktif, atau klien harus tetap memakai fallback dengan status yang jelas.

## Aplikasi Android

### Auth

- Password sign-in, signup, sign-out, refresh token.
- Google ID token sign-in dan OAuth authorize/deep-link callback.
- Baca identitas auth, recovery password, verifikasi password lama, update password.
- Profil `users`: baca/buat/update sendiri; daftar user dan hapus akun oleh staff/admin.
- Endpoint/flow yang setara perlu mempertahankan format token dan callback agar token yang sudah tersimpan dapat dimigrasikan dengan aman.

### Data dan operasi domain

- `users`: profil, pengajuan/verifikasi pemilik, status aktif/role, dokumen verifikasi.
- `kosts`: katalog publik, filter/pencarian/detail, CRUD pemilik, moderasi, arsip/status, pengajuan ulang.
- `favorites`: list/add/remove; statistik jumlah favorit kost pemilik.
- `chats`, `messages`: daftar/buat percakapan, kirim pesan, tandai terbaca, update ringkasan/unread.
- `reports`: kirim laporan kost dan moderasi status/tindakan.
- `activity_logs`: buat dan baca log aktivitas.
- `user_blocks`, `user_reports`: block/unblock, cek relasi blokir, laporkan pengguna.
- `survey_requests`: buat, list, detail, ubah jadwal/status; transisi status harus mengikuti trigger SQL.
- `reviews`: list, cek eligibility berdasarkan survei selesai, buat/update review; rating kost dihitung trigger.
- `app_events`, `crash_reports`: kirim analytics/crash; staff dapat membaca agregat.
- RPC: `owner_favorite_count`, `admin_delete_user`, `delete_my_account`, `owner_kost_stats`, `admin_funnel`, `resubmit_kost`.

### Storage dan realtime

- Storage publik `kost-images`: upload, baca URL publik, update/delete sesuai ownership.
- Storage privat `verification-docs`: upload dan signed-read untuk pemilik/staf; path dibatasi ke `{user_id}/...`.
- Realtime WebSocket untuk perubahan `messages` dan `chats`; FastAPI/Vercel belum punya pengganti realtime. Polling REST bukan pengganti yang transparan.

Rute baca chat FastAPI tercantum di OpenAPI namun sementara menolak akses dengan
`IDENTITY_MAPPING_REQUIRED`. ID domain runtime terbukti numerik (termasuk
`chats.user_id`, `messages.sender_id`, dan `kosts.owner_id`), sementara Auth
memberi UUID; migrasi lokal yang membandingkan kedua bentuk ID tidak cocok
dengan tipe runtime. Semua operasi chat tetap di jalur lama sampai mapping dan
policy RLS production yang benar tersedia.

### API eksternal yang bukan backend proyek

- API wilayah Indonesia (provinsi/kota/kecamatan/kelurahan) dan Nominatim/OpenStreetMap geocoding dipanggil langsung dari Android. Tidak termasuk endpoint bisnis FastAPI kecuali diputuskan perlu proxy/cache.

## Ketidakcocokan data yang perlu adapter

- UI Admin memakai nama field camelCase dan entitas dashboard sendiri (`name`, `area`, `price`, `rooms`, `photo`); Android/Supabase memakai snake_case (`nama_kost`, `alamat`, `harga`, `total_kamar`, `thumbnail_url`, dll.).
- Admin mengharapkan snapshot penuh `data` setelah mutasi; Android memakai DTO/response per resource.
- Struktur Admin mencakup iklan, setting sistem, release APK, sesi, notifikasi, audit dan role marketing; tabel/policy Supabase untuk semua ini belum ditemukan di dua migrasi Android yang diperiksa.
- Beberapa nama table pada Android muncul di migrasi (`users`, `kosts`, `chats`, `messages`, `reports`, `activity_logs`, `favorites`, dan fitur industri), tetapi definisi schema dasar produksi tidak ada di repo ini. Migrasi lokal bukan bukti bahwa migrasi sudah diterapkan pada Supabase production.
- Pemeriksaan read-only pada database yang dikonfigurasi untuk FastAPI mengonfirmasi schema `kosts` produksi memakai `name`, `address`, `description`, `province`, `city`, `district`, dan `facilities`; kolom harga (`harga`, `price`, atau kandidat umum lain) tidak ada. DTO/migrasi Android mengharapkan `nama_kost`, `alamat`, `deskripsi`, `provinsi`, `kota`, `kecamatan`, `fasilitas`, dan `harga`. Karena itu API katalog tidak boleh langsung dipakai Android sebelum model harga/schema sumber diputuskan.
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
