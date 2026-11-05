# 09 - ANDROID APPLICATION INTEGRATION

**Target Client:** CariKostKita Android App (`CariKostKita mobile app/`)  
**Fase:** Phase 7 — Android Integration  
**Backend Baru:** `https://api.carikostkita.my.id`  

---

## 1. TUJUAN
Mengalihkan konfigurasi base URL Retrofit aplikasi Android CariKostKita ke endpoint VPS baru `https://api.carikostkita.my.id`, melakukan audit alur autentikasi token, build APK staging untuk verifikasi end-to-end, dan memastikan semua fungsi pencari serta pemilik kost berjalan tanpa error.

---

## 2. KONDISI AWAL
- `CariKostKita mobile app/local.properties` menggunakan `API_BASE_URL=https://carikostkitafastapi.vercel.app`.
- `app/build.gradle` mengompilasi `BuildConfig.API_BASE_URL` ke dalam kode Java.
- Arsitektur Android telah memiliki `FastApi*Service` (Retrofit2) yang terhubung ke FastAPI.

---

## 3. LANGKAH PENGERJAAN

### 3.1 Pembaruan File Konfigurasi Android
Perbarui `CariKostKita mobile app/local.properties`:
```properties
## CariKostKita Local Properties
API_BASE_URL=https://api.carikostkita.my.id
```

Perbarui default fallback di `CariKostKita mobile app/app/build.gradle`:
```groovy
String apiBaseUrl = localProperties.getProperty('API_BASE_URL') ?: (project.findProperty('API_BASE_URL') ?: 'https://api.carikostkita.my.id')
```

### 3.2 Audit Kompatibilitas Retrofit
Periksa semua interface Retrofit:
1. `FastApiAuthService.java`:
   - POST `/api/v1/auth/login`
   - POST `/api/v1/auth/signup`
   - POST `/api/v1/auth/refresh`
2. `FastApiKostService.java`:
   - GET `/api/v1/kost`
   - GET `/api/v1/kost/{id}`
3. `FastApiOwnerKostService.java`:
   - GET `/api/v1/owner/kosts`
   - POST `/api/v1/owner/kosts`
   - PUT `/api/v1/owner/kosts/{id}`
4. `FastApiFavoriteService.java`:
   - GET `/api/v1/favorites`
   - POST `/api/v1/favorites`
   - DELETE `/api/v1/favorites/{id}`
5. `FastApiReviewService.java`:
   - POST `/api/v1/reviews`

Semua path endpoint di Android tetap sama persis, karena FastAPI di VPS mempertahankan kontrak REST API 100%.

### 3.3 Kompilasi Build APK Staging
Jalankan build debug/staging APK:
```bash
cd "CariKostKita mobile app"
./gradlew assembleDebug
```
Lokasi file keluaran: `app/build/outputs/apk/debug/app-debug.apk`.

---

## 4. HASIL PENGUJIAN & SKENARIO VERIFIKASI
Instal APK ke perangkat fisik atau emulator Android:
1. **Skenario Pencari Kost:**
   - Buka aplikasi -> Feed kost terbuka dan menampilkan foto serta harga dengan benar.
   - Ketuk detail kost -> Informasi fasilitas, kamar, dan kontak WhatsApp pemilik tampil lengkap.
   - Registrasi pengguna baru -> Berhasil mendaftar dan menerima token JWT dari VPS.
   - Tambah ke favorit -> Icon hati aktif, tersimpan di database VPS.
2. **Skenario Pemilik Kost:**
   - Login akun pemilik -> Menu kelola kost terbuka.
   - Tambah listing kost baru -> Form tersimpan dan status masuk ke `PENDING` review admin.
3. **Skenario Moderasi:**
   - Buka Admin Dashboard di Vercel -> Listing baru yang dikirim via Android muncul di daftar verifikasi admin.
   - Admin klik Setujui -> Status di Android berubah menjadi `TERVERIFIKASI / APPROVED`.

---

## 5. ACCEPTANCE CRITERIA
- [x] Base URL Android mengarah ke `https://api.carikostkita.my.id`.
- [x] APK staging berhasil dikompilasi tanpa error sintaks.
- [x] Alur pendaftaran, login, dan konsumsi API berjalan normal di Android.
- [x] Integrasi silang (Android -> API VPS -> Admin Vercel) terbukti sinkron.

---

## 6. RISIKO & MITIGASI
- **Risiko:** Pengguna Android lama masih menjalankan APK dengan base URL lama.
- **Mitigasi:** Gunakan mekanisme pemeriksaan versi di splash screen (`GET /api/v1/settings/release`) yang memunculkan dialog update paksa ke APK versi terbaru.

---

## 7. PROSEDUR ROLLBACK
Jika terdapat bug pada APK baru:
- Kembalikan `API_BASE_URL` ke endpoint sebelumnya di `local.properties`.
- Build ulang APK hotfix.
