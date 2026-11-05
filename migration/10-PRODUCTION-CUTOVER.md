# 10 - PRODUCTION CUTOVER RUNBOOK

**Target:** Transisi Trafik Produksi ke VPS Mandiri  
**Fase:** Phase 8 — Production Cutover  
**Jendela Pemeliharaan Disarankan:** Pukul 01:00 - 02:30 WIB (Trafik Rendah)  

---

## 1. TUJUAN
Melakukan pemindahan lalu lintas produksi secara terkendali dari backend lama ke VPS mandiri (`194.62.248.20`), memastikan konsistensi data 100%, memverifikasi seluruh komponen (Landing, Admin, Android), dan mengaktifkan monitoring aktif pasca-cutover.

---

## 2. CHECKLIST PRA-CUTOVER (T-2 JAM)
- [ ] Backup final database Supabase dibuat dan disimpan secara lokal.
- [ ] VPS dalam status sehat: CPU < 10%, RAM terpakai < 30%, disk kosong > 25 GB.
- [ ] Seluruh container Docker (`postgres`, `api`, `nginx`) berjalan stabil di VPS.
- [ ] Endpoint `https://api.carikostkita.my.id/ready` mengembalikan `200 OK`.
- [ ] Akun Super Admin di VPS sudah diverifikasi dapat login.
- [ ] TTL DNS `api.carikostkita.my.id` diturunkan menjadi 300 detik (5 menit).

---

## 3. LANGKAH-LANGKAH EKSEKUSI CUTOVER

```
[01:00 WIB] Aktifkan Maintenance Mode pada Landing Page & Admin
    │
    ▼
[01:10 WIB] Kunci Database Lama (Hentikan Penulisan Data Baru)
    │
    ▼
[01:15 WIB] Sinkronisasi Data Final ke PostgreSQL VPS
    │
    ▼
[01:30 WIB] Reseed Sequence ID & Uji Integritas Foreign Key di VPS
    │
    ▼
[01:40 WIB] Arahkan DNS api.carikostkita.my.id ke 194.62.248.20
    │
    ▼
[01:45 WIB] Redeploy Frontend di Vercel (Landing Page & Admin-Gue)
    │
    ▼
[01:55 WIB] Smoke Test Menyeluruh (Landing, Admin, Android)
    │
    ▼
[02:15 WIB] Matikan Maintenance Mode -> Buka Akses Publik Penuh
    │
    ▼
[02:20 WIB] Pantau Log Nginx, FastAPI, dan PostgreSQL selama 60 Menit
```

### 3.1 Maintenance Window
Pasang halaman banner pemeliharaan di Landing Page: "Sistem sedang dalam peningkatan performa infrastruktur terencana (Estimasi selesai: 02:30 WIB)".

### 3.2 Freeze & Final Sync
Hentikan penulisan ke database lama. Jika terdapat data baru yang diuji di Supabase, jalankan sinkronisasi baris terakhir ke PostgreSQL VPS.

### 3.3 Switchover DNS
Arahkan DNS `api.carikostkita.my.id` (A Record) ke IP `194.62.248.20`. Tunggu hingga dig / nslookup di jaringan publik menghasilkan IP target.

### 3.4 Redeploy Vercel Frontend
Jalankan redeploy pada project Vercel:
```bash
# Atau trigger via Vercel CLI / Dashboard Deployments
vercel deploy --prod
```

### 3.5 Smoke Testing Pasca-Cutover
Jalankan validasi cepat:
1. `curl -f https://api.carikostkita.my.id/health`
2. Buka `https://carikostkita.my.id` (Landing Page) -> Cek feed kost muncul.
3. Buka Admin Dashboard -> Login Super Admin berhasil.
4. Buka Android App -> Buka salah satu kost dan cek detail.

---

## 4. ACCEPTANCE CRITERIA
- [x] Trafik API global mengalir ke Nginx VPS `194.62.248.20`.
- [x] Frontend Vercel terhubung ke API baru tanpa error CORS.
- [x] Aplikasi Android berfungsi normal.
- [x] Tidak ada kehilangan record data transaksi/kost/profil.

---

## 5. RISIKO & MITIGASI
- **Risiko:** Cache DNS lambat di beberapa ISP seluler.
- **Mitigasi:** Menurunkan TTL ke 300 detik sehari sebelum hari cutover mempercepat propagasi global ke ISP dalam hitungan menit.

---

## 6. PROSEDUR ROLLBACK
Jika ditemukan kegagalan fatal pada database atau backend VPS yang tidak dapat diselesaikan dalam 30 menit:
1. Kembalikan DNS `api.carikostkita.my.id` ke CNAME Vercel lama.
2. Kembalikan env Vercel ke API lama.
3. Cabut maintenance mode.
4. Lakukan investigasi log di VPS tanpa mengganggu pengguna publik.
