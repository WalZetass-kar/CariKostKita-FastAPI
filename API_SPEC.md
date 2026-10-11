# Spesifikasi REST API Awal

**Catatan:** rancangan ini bukan klaim bahwa semua tabel/fitur sudah
ada. Cocokkan dengan schema Supabase produksi dan perilaku aplikasi aktual
sebelum implementasi.

## Status implementasi saat ini

**Batas produksi penting:** pemeriksaan PostgREST tanpa membaca record
menunjukkan ID domain di `users`, `kosts`, `favorites`, `chats`, dan `messages`
berperilaku sebagai integer signed 64-bit, sementara Supabase Auth memberi UUID.
Tidak ada kolom bridge Auth yang ditemukan. Karena itu endpoint privat yang
memfilter tabel memakai UUID Auth belum terbukti interoperabel dan dapat
mengembalikan `503`; OpenAPI atau tes mock bukan bukti cutover. `GET
/api/v1/me` hanya mengembalikan identitas Auth tanpa membaca tabel domain.

Kontrak yang benar-benar aktif dan terlihat di `/docs`:

- `GET /health` — publik, liveness layanan.
- `GET /settings` — publik, nomor WhatsApp landing page.
- `GET /latest-release` — publik, URL APK aktif.
- `GET /api/v1/me` — memerlukan `Authorization: Bearer <Supabase access token>`;
  memverifikasi identitas melalui Supabase Auth.
- Auth adapter: `POST /api/v1/auth/login|signup|refresh|google|recover`,
  `GET /api/v1/auth/authorize|user`, `PUT /api/v1/auth/password`, and
  `POST /api/v1/auth/logout`. Credentials are forwarded only to fixed Supabase
  Auth operations; provider errors are sanitized and OAuth/recovery redirects
  are allowlisted.
- `GET /api/v1/kost` dan `GET /api/v1/kost/{kost_id}` — hanya listing aktif
  berstatus `APPROVED`; paginasi dibatasi maksimal 100 baris.
- `GET /api/v1/favorites`, `POST /api/v1/favorites/{kost_id}`, dan
  `DELETE /api/v1/favorites/{kost_id}` — terikat ke identitas JWT dan memakai
  client Supabase terpisah per request agar token pengguna tidak tercampur.
- `POST /api/v1/admin/auth/login`, `GET /api/v1/admin/auth/user`, dan
  `POST /api/v1/admin/auth/logout` — akses hanya untuk role tepercaya
  `developer`/`admin`/`moderator`; `developer` dipetakan ke `super_admin`.
  Role `marketing` sengaja ditolak karena belum ada di schema/migrasi tepercaya.

`GET|PUT|PATCH /api/v1/me/profile` dirancang membaca profil sendiri, membuat profil
yang belum ada secara idempoten, atau mengubah profil sendiri melalui JWT
terverifikasi dan RLS. Implementasi belum kompatibel dengan ID numerik
production sampai identity bridge dipasang: provisioning saat ini mencoba
menggunakan UUID Auth pada kolom ID domain. Provisioning selalu mengikat ID/email dari token dan
memasang role awal `user`. Response memetakan kolom database `name` menjadi
`nama` untuk kompatibilitas klien. Field yang dapat diubah hanya `nama`,
`no_hp`, `bio`, dan `avatar_url`; role, status akun, dan verifikasi tidak bisa
diubah melalui endpoint ini.

`GET /api/v1/favorites/{kost_id}` juga tersedia untuk mengecek satu favorit
pengguna aktif; identitas berasal dari bearer token, bukan `user_id` klien.

Endpoint lain di bawah adalah rancangan, bukan endpoint aktif. Aplikasi jangan
menggunakannya sampai implementasi dan verifikasi RLS selesai.

Admin read-only awal didefinisikan pada `GET /api/v1/admin/kosts` dan
`GET /api/v1/admin/kosts/{kost_id}`. Keduanya memerlukan role aktif
`developer`/`admin`/`moderator`, lalu query database tetap memakai JWT pengguna
dan mengikuti RLS. Respons memakai kolom schema `kosts` aktual; endpoint ini
belum menggantikan seluruh kontrak BFF Admin-Gue. Validasi role saat ini juga
mencari `users.id` memakai UUID Auth; fase admin menunggu identity bridge.

Direktori moderasi pengguna didefinisikan pada `GET /api/v1/admin/users` dan
`GET /api/v1/admin/users/{user_id}`. Field response dibatasi ke identitas,
kontak dasar, role, status aktif/verifikasi, dan waktu pembuatan; filter role
dan status hanya menerima nilai yang didukung; akses admin menunggu identity
bridge karena validasi role menggunakan `users.id`.

Rute chat terdaftar pada `GET /api/v1/chats`, `GET /api/v1/chats/{chat_id}`,
dan `GET /api/v1/chats/{chat_id}/messages`, tetapi request terautentikasi
sementara gagal-tertutup dengan `503 IDENTITY_MAPPING_REQUIRED`. Pemeriksaan
schema production membuktikan ID `users`, `kosts`, `favorites`, `chats`, dan
`messages` bertipe numerik, sedangkan Supabase Auth mengidentifikasi pengguna
dengan UUID; tidak ada kolom penghubung Auth yang ditemukan. Membandingkan UUID
langsung ke kolom numerik akan gagal, dan menyimpulkan ID lewat email tidak
aman. Jangan arahkan klien ke rute ini sebelum mapping tepercaya serta policy
RLS berbasis mapping dipasang dan diuji. Pembuatan chat/pesan, penandaan dibaca,
dan realtime juga belum dimigrasikan.

Inventaris lengkap pemanggilan API pada Admin-Gue, Landing Page, dan aplikasi
Android tersedia di [`docs/CLIENT_API_AUDIT.md`](docs/CLIENT_API_AUDIT.md).

## Aturan

-   Base URL production: `https://carikostkitafastapi.vercel.app`.
-   Endpoint privat memakai `Authorization: Bearer <access_token>`.
-   Jangan menaruh token dalam query string.
-   Jangan mengembalikan record database mentah jika ada kolom internal.
-   Semua tabel/kolom harus diverifikasi terlebih dahulu.

## Health

  ------------------------------------------------------------------------------
  Method            Path                     Akses             Tujuan
  ----------------- ------------------------ ----------------- -----------------
  GET               `/health`                Publik            Status API tanpa
                                                               detail internal

  GET               `/health/dependencies`   Internal atau     Tes dependency
                                             tidak             tanpa membocorkan
                                             dipublikasikan    host/key
  ------------------------------------------------------------------------------

## Profil

  Method   Path           Akses   Tujuan
  -------- -------------- ------- ----------------------------------
  GET      `/api/v1/me`          Login   Identitas auth terverifikasi
  GET      `/api/v1/me/profile`  Login   Profil pengguna aktif sendiri
  PUT      `/api/v1/me/profile`  Login   Provision profil sendiri
  PATCH    `/api/v1/me/profile` Login   Ubah field profil yang diizinkan

## Kost

  --------------------------------------------------------------------------------------
  Method            Path                             Akses             Tujuan
  ----------------- -------------------------------- ----------------- -----------------
  GET               `/api/v1/kost`                   Publik sesuai     Listing publik
                                                     policy            dengan pagination

  GET               `/api/v1/kost/{kost_id}`         Publik sesuai     Detail listing
                                                     policy            

  POST              `/api/v1/owner/kost`             Pemilik           Buat listing

  PATCH             `/api/v1/owner/kost/{kost_id}`   Pemilik +         Ubah listing
                                                     ownership         sendiri

  GET               `/api/v1/owner/kost`             Pemilik           Listing milik
                                                                       sendiri
  --------------------------------------------------------------------------------------

Filter dan status publikasi mengikuti kolom aktual. Jangan tampilkan
listing pending jika aturan produk mensyaratkan approval.

## Favorit

-   `GET /api/v1/favorites`
-   `POST /api/v1/favorites/{kost_id}`
-   `DELETE /api/v1/favorites/{kost_id}`

Semua data favorit harus terikat pada identitas terverifikasi.

## Storage

-   `POST /api/v1/storage/upload-url` --- hanya jika signed-upload flow
    dipilih.
-   `GET /api/v1/storage/read-url` --- hanya bila signed read URL
    diperlukan.

Bucket, MIME type, ukuran, path, dan masa berlaku ditentukan setelah
audit project Storage B.

## Admin

Contoh kandidat jika didukung schema:
`GET /api/v1/admin/owners/pending`,
`POST /api/v1/admin/owners/{id}/approve`,
`GET /api/v1/admin/kost/pending`, dan endpoint approval listing. Semua
endpoint wajib memeriksa role admin dan mencatat aksi sensitif.

## Error format

``` json
{
  "detail": "Unable to retrieve data.",
  "code": "DATA_UNAVAILABLE"
}
```

Jangan mengembalikan stack trace, SQL, host, password, token, atau
detail internal.
