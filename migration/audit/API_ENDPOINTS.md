# API ENDPOINTS INVENTORY

**Backend Service:** CariKostKita FastAPI  
**Total Routes:** 97 registered routes  
**Status Audit:** Verified against live FastAPI application instance  

---

## 1. PUBLIC & HEALTH ENDPOINTS
| Method | Path | Deskripsi |
|---|---|---|
| `GET` | `/health` | Liveness check server |
| `GET` | `/ready` | Readiness check (validasi koneksi pool PostgreSQL) |
| `GET` | `/` | Portal status dan API landing metadata |
| `GET` | `/latest-release` | Redirect langsung ke file APK rilis resmi |
| `GET` | `/settings` | Pengaturan platform publik |
| `GET` | `/api/v1/contract` | Kontrak versi API publik |
| `GET` | `/api/v1/public/settings` | Konfigurasi publik (WhatsApp, APK URL, App URL) |
| `GET` | `/api/v1/public/settings/ads` | Daftar iklan banner publik |
| `GET` | `/api/v1/public/settings/version` | Versi platform dan revisi |
| `GET` | `/api/v1/public/owners/{owner_id}` | Profil publik pemilik kost terverifikasi |

---

## 2. AUTHENTICATION & IDENTITY (`/api/v1/auth`)
| Method | Path | Deskripsi |
|---|---|---|
| `POST` | `/api/v1/auth/login` | Login pengguna (pencari / pemilik), mengembalikan JWT Bearer |
| `POST` | `/api/v1/auth/signup` | Registrasi akun baru |
| `POST` | `/api/v1/auth/refresh` | Perpanjangan access token via refresh token |
| `POST` | `/api/v1/auth/google` | Pertukaran token Google OAuth |
| `POST` | `/api/v1/auth/logout` | Revokasi sesi pengguna |
| `PUT` | `/api/v1/auth/password` | Pembaruan password akun terotentikasi |
| `POST` | `/api/v1/auth/recover` | Permintaan reset password via email |
| `GET` | `/api/v1/auth/user` | Detail user aktif dari payload token JWT |

---

## 3. KOST CATALOG (`/api/v1/kost`)
| Method | Path | Deskripsi |
|---|---|---|
| `GET` | `/api/v1/kost` | Katalog kost publik (filter nama, gender, harga min/max, fasilitas) |
| `GET` | `/api/v1/kost/{kost_id}` | Detail lengkap listing kost |
| `GET` | `/api/v1/kost/{kost_id}/rooms` | Daftar tipe kamar pada suatu kost |

---

## 4. USER INTERACTIONS & ME (`/api/v1/me` & others)
| Method | Path | Deskripsi |
|---|---|---|
| `GET` | `/api/v1/me` | Ringkasan profil akun pengguna aktif |
| `GET` | `/api/v1/me/profile` | Data detail profil |
| `PUT` / `PATCH` | `/api/v1/me/profile` | Ubah profil (nama, no_hp, dll.) |
| `POST` | `/api/v1/me/avatar` | Upload foto avatar pengguna |
| `GET` | `/api/v1/favorites` | Daftar kost favorit milik pengguna |
| `GET` | `/api/v1/favorites/availability` | Ketersediaan kamar pada kost favorit |
| `POST` | `/api/v1/favorites/{kost_id}` | Tambah favorit |
| `DELETE` | `/api/v1/favorites/{kost_id}` | Hapus favorit |
| `GET` | `/api/v1/chats` | Daftar thread percakapan |
| `POST` | `/api/v1/chats` | Buat percakapan baru |
| `GET` | `/api/v1/chats/{chat_id}/messages`| Daftar pesan dalam chat |
| `POST` | `/api/v1/chats/{chat_id}/messages`| Kirim pesan teks |
| `PATCH` | `/api/v1/chats/{chat_id}/read` | Tandai pesan sudah dibaca |
| `GET` | `/api/v1/me/unread-messages` | Total pesan belum terbaca |
| `GET` | `/api/v1/reviews/{kost_id}` | Daftar ulasan kost |
| `PUT` | `/api/v1/reviews/{kost_id}` | Kirim atau perbarui rating/ulasan |
| `GET` | `/api/v1/surveys` | Jadwal survey kost pengguna |
| `POST` | `/api/v1/surveys` | Ajukan jadwal survey |
| `POST` | `/api/v1/reports` | Laporan pelanggaran listing kost |
| `POST` | `/api/v1/me/user-reports/{chat_id}`| Laporan pelanggaran pengguna dari ruang chat |
| `POST` | `/api/v1/me/blocks/{other_user_id}`| Blokir pengguna |
| `DELETE` | `/api/v1/me/blocks/{other_user_id}`| Buka blokir pengguna |
| `POST` | `/api/v1/me/crash-reports` | Telemetri error aplikasi Android |
| `POST` | `/api/v1/analytics/events` | Pelacakan event analitik aplikasi |

---

## 5. OWNER PORTAL (`/api/v1/me/owner-*`)
| Method | Path | Deskripsi |
|---|---|---|
| `GET` | `/api/v1/me/owner-kosts` | Daftar listing milik pemilik yang sedang login |
| `PATCH` | `/api/v1/me/owner-kosts/{kost_id}/status` | Ubah status ketersediaan (Aktif / Penuh) |
| `POST` | `/api/v1/me/owner-kosts/{kost_id}/resubmit` | Ajukan ulang listing yang sempat ditolak |
| `GET` | `/api/v1/me/owner-stats/favorites` | Agregat total pengguna yang memfavoritkan kost milik pemilik |
| `POST` | `/api/v1/me/owner-verification` | Ajukan permohonan verifikasi identitas pemilik kost |

---

## 6. ADMIN DASHBOARD (`/api/v1/admin/*`)
| Method | Path | Deskripsi |
|---|---|---|
| `POST` | `/api/v1/admin/auth/login` | Login staf/superadmin |
| `GET` | `/api/v1/admin/overview` | Ringkasan statistik (KPI, total listing, active users) |
| `GET` | `/api/v1/admin/kosts` | Daftar seluruh listing kost untuk moderasi |
| `PATCH` | `/api/v1/admin/kosts/{kost_id}/status` | Setujui / tolak listing kost |
| `DELETE` | `/api/v1/admin/kosts/{kost_id}` | Hapus listing kost |
| `POST` | `/api/v1/admin/kosts/bulk-delete` | Hapus massal listing kost (atomik) |
| `POST` | `/api/v1/admin/kosts/bulk-verify` | Setujui massal listing kost |
| `GET` | `/api/v1/admin/kosts/import/template` | Unduh template import data Excel |
| `POST` | `/api/v1/admin/kosts/import/preview` | Preview file Excel kost sebelum commit |
| `POST` | `/api/v1/admin/kosts/import/commit` | Eksekusi import massal data kost |
| `GET` | `/api/v1/admin/users` | Daftar seluruh pengguna sistem |
| `PATCH` | `/api/v1/admin/users/{user_id}` | Nonaktifkan / moderasi pengguna |
| `GET` | `/api/v1/admin/reports` | Daftar laporan masuk |
| `PATCH` | `/api/v1/admin/reports/{report_id}` | Tindak lanjuti laporan |
| `GET` | `/api/v1/admin/owner-verifications` | Daftar berkas permohonan verifikasi pemilik |
| `PATCH` | `/api/v1/admin/owner-verifications/{id}`| Setujui / tolak verifikasi pemilik |
| `GET` | `/api/v1/admin/settings` | Pengaturan konfigurasi platform |
| `PATCH` | `/api/v1/admin/settings` | Simpan revisi baru pengaturan platform |
| `GET` | `/api/v1/admin/activity-logs` | Audit trail jejak aktivitas sistem |
