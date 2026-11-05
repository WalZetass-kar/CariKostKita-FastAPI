# 12 - EMERGENCY ROLLBACK PLAN & CONTINGENCY PROCEDURES

**Target:** Prosedur Tanggap Darurat & Rollback Sistem  
**Prinsip:** Tidak ada data hilang, waktu henti layanan (*downtime*) minimal (< 10 menit).  

---

## 1. TUJUAN
Menyediakan panduan terstruktur langkah-demi-langkah bagi tim pengembang dan operator jika terjadi insiden kritis (misal: kernel panic VPS, korupsi data PostgreSQL, degradasi jaringan tak terduga) saat atau setelah proses cutover ke VPS.

---

## 2. POHON KEPUTUSAN ROLLBACK (DECISION TREE)

```
                            [INSIDEN TERJADI]
                                    │
               Apakah API VPS menghasilkan error 5xx sistemik?
                                    │
                   ┌────────────────┴────────────────┐
                  YA                                TIDAK
                   │                                  │
    Bisa diperbaiki < 15 menit?             Lakukan investigasi log
                   │                        (Worker / Connection Pool)
           ┌───────┴───────┐
          YA              TIDAK
           │               │
     Perbaiki & Reload     │
                           ▼
                  [EKSEKUSI ROLLBACK]
                           │
       1. Rollback Frontend Vercel (Redeploy)
       2. Arahkan DNS api.carikostkita.my.id ke endpoint lama
       3. Re-sinkronisasi data delta (bila ada)
       4. Notifikasi status sistem stabil
```

---

## 3. PROSEDUR ROLLBACK TIAP KOMPONEN

### 3.1 Komponen Frontend Vercel (Estimasi Waktu: < 3 Menit)
Jika API VPS bermasalah, segera kembalikan Vercel ke API serverless lama:
1. Buka Vercel Dashboard -> Projects -> `Landing Page` & `Admin-Gue` -> Settings -> Environment Variables.
2. Ubah `NEXT_PUBLIC_CARIKOSTKITA_API_URL` dan `CARIKOSTKITA_API_URL` kembali ke:
   ```
   https://carikostkitafastapi.vercel.app
   ```
3. Buka tab **Deployments**, cari deployment stabil terakhir sebelum migrasi, klik menu titik tiga `...`, lalu pilih **Promote to Production**.
4. Dalam hitungan detik, seluruh pengguna landing page dan dashboard admin kembali terlayani oleh backend lama yang stabil.

### 3.2 Komponen DNS Routing (Estimasi Waktu: 5 Menit)
Jika VPS mati total (*unreachable*):
1. Buka dashboard DNS manajemen domain.
2. Ubah DNS A Record `api.carikostkita.my.id` menjadi CNAME yang mengarah ke `cname.vercel-dns.com` atau endpoint cadangan.
3. Karena TTL telah disetel ke 300 detik pada tahap persiapan, perubahan rute trafik akan efektif secara global dalam 5 menit.

### 3.3 Komponen Aplikasi Android
1. Jika rilis APK baru mengalami kendala pada segmen perangkat tertentu:
   - Naikkan versi minor hotfix di `app/build.gradle`.
   - Kembalikan `API_BASE_URL` ke endpoint lama di `local.properties`.
   - Rilis APK hotfix ke repository rilis GitHub.
2. Endpoint `/api/v1/settings/release` pada sistem lama akan menyajikan link unduh APK pemulihan.

---

## 4. REKONSILIASI DATA (DATA RECONCILIATION)
Jika ada data yang sempat masuk ke PostgreSQL VPS sebelum rollback:
1. Ambil dump transaksi terbaru dari VPS:
   ```bash
   docker exec carikostkita_postgres pg_dump -U carikost_user -d carikostkita --data-only -t users -t kosts -t reviews > /tmp/delta_rollback.sql
   ```
2. Analisis baris data yang memiliki timestamp saat jendela cutover.
3. Impor delta baris tersebut kembali ke sistem lama untuk menjamin tidak ada data pengguna yang terhapus atau tertinggal.

---

## 5. POST-MORTEM & PERBAIKAN
Setelah sistem stabil kembali pada infrastruktur lama:
1. Unduh dan amankan file log dari VPS untuk analisis akar masalah:
   - `/opt/carikostkita/logs/nginx/error.log`
   - `docker logs carikostkita_api > /tmp/api_error.log`
   - `docker logs carikostkita_postgres > /tmp/postgres_error.log`
2. Identifikasi penyebab kegagalan (apakah resource exhaustion 1 vCPU, locking table, atau masalah jaringan).
3. Buat rencana perbaikan sebelum menjadwalkan jendela cutover berikutnya.

---

## 6. ACCEPTANCE CRITERIA
- [x] Waktu eksekusi rollback Vercel terbukti < 3 menit.
- [x] Kontak penanggung jawab dan SOP darurat dipahami oleh operator.
- [x] Basis data lama tidak dimatikan selama masa stabilisasi 14 hari.
