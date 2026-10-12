# Peta Endpoint Lama — Tahap 0

Status: **PARTIAL**  
Sumber: `../Laravel APi/routes/api.php`, Android, Admin-Gue, dan Landing Page.  
Prefix Laravel efektif: `/api` dan `/api/v1` (keduanya diregistrasikan). Tidak ada pemanggilan jaringan yang dijalankan dalam audit ini.

## Route Laravel yang terdaftar

| Kelompok | Endpoint | Akses | Klien/penggunaan yang teridentifikasi | Catatan migrasi |
|---|---|---|---|---|
| Health & app | `GET /health`, `GET /app/latest-release`, `GET /app/settings`, `GET /app/ads/active`; `POST /app/ads/{id}/click`, `/app/crashes`, `/app/events` | Publik | Landing memakai FastAPI `/settings` + `/latest-release`; Android event memakai `/api/v1/analytics/events`; CrashReporter mencoba `/api/v1/me/crash-reports` saat sesi aktif | Crash FastAPI memetakan schema runtime dan identitas melalui bridge; migration/RLS masih lokal dan fallback direct PostgREST dipertahankan hanya untuk logout atau HTTP 404. |
| Auth | `POST /register`, `/login`, `/auth/register`, `/auth/login`, `/auth/google`, `/auth/google-login`, `/google-login`, `/auth/v1/token`, `/auth/v1/signup`, `/auth/v1/logout`, `/auth/v1/recover`; `GET/PUT /auth/v1/user` | Campuran; beberapa tidak dibungkus Sanctum | Android | Banyak alias kompatibilitas. Audit autentikasi produksi sebelum menentukan endpoint FastAPI tunggal. |
| Katalog publik | `GET /kosts`, `/kosts/map`, `/kosts/{id}`, `/kosts/{kost}/rooms` | Publik | Android | Prioritas P1; butuh aturan publikasi aktual. |
| Profil | `POST /logout`, `/auth/logout`; `GET /user`, `/user/profile`; `PUT /user/profile`, `/user/password`; `DELETE /user/account`; `POST /user/verification` | Sanctum | Android | Jadikan `/api/v1/me` dan operasi eksplisit setelah auth diputuskan. |
| Favorit | `GET /favorites`; `POST/DELETE /favorites/{kost}` | Sanctum | Android | Terikat identitas token, tidak menerima user ID dari body. |
| Chat | `GET/POST /chats`; `GET/POST /chats/{chat}/messages`; `PATCH /chats/{chat}/read` | Sanctum | Android | P2; audit peserta dan realtime sebelum migrasi. |
| Survey, review, safety | `GET/POST /surveys`, `PATCH /surveys/{id}/cancel`, `POST /reviews`, `/safety/block`, `/safety/report-user`, `/reports/kost`, `/reports` | Sanctum | Android | P2; pindahkan setelah schema/policy confirmed. |
| Notifikasi | `GET /notifications`, `PATCH /notifications/{id}/read`, `POST /notifications/read-all`, `/notifications/fcm-token`, `/user/fcm-token` | Sanctum | Android | P2. |
| Pemilik | `GET/POST /owner/kosts`, `PUT/DELETE /owner/kosts/{kost}`, `POST /owner/kosts/{kost}/resubmit`, `GET /owner/analytics`, `/owner/surveys`, `PATCH /owner/surveys/{id}` | Sanctum + `pemilik,admin` | Android | P1 untuk kost; ownership harus server-side. |
| Kamar/media | `POST /owner/kosts/{kost}/rooms`; `PUT/DELETE /owner/rooms/{room}`; `POST /owner/kosts/{kost}/images`; `DELETE /owner/images/{image}`; `PUT /owner/images/{image}/primary` | Sanctum + `pemilik,admin` | Android | P1/P2 sesuai schema; jangan menyalin upload proxy besar. |
| Admin | `/admin/bff/load-all`, dashboard, users, owners, kost moderation, reports, ads, audit logs, releases, settings, notifications | Sanctum + `admin` | Admin-Gue | Lihat route Laravel untuk daftar detail. Implementasi FastAPI harus mengikuti kebutuhan nyata UI, bukan fallback db.json. |
| Gateway kompatibilitas | `GET/POST/PATCH/DELETE /rest/v1/{table}`, `POST /rest/v1/rpc/{fn}`, Storage `/storage/v1/*`, Realtime `/realtime/v1/websocket` | Saat ini tidak dibungkus Sanctum | Android | **Tidak dimigrasikan sebagai endpoint generik.** Ganti dengan endpoint domain yang diizinkan. |

## Peta klien

| Klien | Konfigurasi/panggilan | Dampak migrasi |
|---|---|---|
| Android Java | `SUPABASE_URL` mengarah ke gateway lokal pada `local.properties`; Retrofit memanggil `auth/v1`, `rest/v1`, `storage/v1`, dan realtime. | Perubahan terbesar: Android saat ini bergantung pada API kompatibilitas Supabase, termasuk operasi generik. Migrasi harus bertahap per repository/fitur. |
| Landing Page | FastAPI `GET /settings` dan `GET /latest-release`; fallback ke kontak/APK statis bila request gagal. | Menggunakan `NEXT_PUBLIC_CARIKOSTKITA_API_URL` (origin FastAPI; default `https://carikostkitafastapi.vercel.app`), tanpa alias Laravel `NEXT_PUBLIC_API_URL`. |
| Admin-Gue | proxy `/api/admin/*` meneruskan sebagian operasi ke `NEXT_PUBLIC_API_URL`; `GET /admin/bff/load-all` dipakai untuk data awal, dengan fallback `db.json`. | Kontrak BFF harus diaudit dan fallback mock tidak boleh menjadi sumber produksi. Beberapa operasi UI belum diproxy ke Laravel. |

## Inkompatibilitas yang perlu diselesaikan sebelum cutover

- Spesifikasi FastAPI awal memakai singular `/api/v1/kost`, sedangkan Laravel/Android memakai plural `/kosts`.
- Auth target belum dipilih: route bisnis Laravel memakai Sanctum, Android meniru Supabase GoTrue.
- Admin-Gue mendukung role seperti `super_admin`, `moderator`, dan `marketing`, sedangkan middleware Laravel terutama mengenali admin/developer/pemilik/pencari.
- Jangan mengganti base URL Android sampai endpoint domain ekuivalen diuji dengan data dan otorisasi produksi.
