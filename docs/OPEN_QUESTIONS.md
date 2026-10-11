# Pertanyaan Terbuka dan Blocker — Tahap 0

Status: **OPEN**

## Harus dijawab sebelum Tahap 1–5

1. Apakah Project A benar memakai Supabase Auth di produksi, atau Laravel Sanctum adalah mekanisme autentikasi resmi?
2. Apa pemetaan identitas resmi antara `auth.uid()` (UUID) dan `users.id` (runtime menerima numerik)? Kolom bridge tepercaya belum ditemukan; perlu disepakati dan dipasang sebelum endpoint user/domain dapat berfungsi aman.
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
