# Laporan Redesign Landing Page CariKostKita

> **Laporan historis (22 Oktober 2026, v1.1.1).** Angka versi/ukuran di sini
> adalah kondisi saat redesign. Status rilis terkini ada di
> `docs/SETTINGS_SINGLE_SOURCE.md`.

Tanggal: 22 Oktober 2026
Brief: `redesign-prompt.txt`
Deploy: `carikostkita-landing` (Vercel) — commit `69b7256`

---

## 1. Ringkasan kondisi UI sebelum redesign

Landing page berjalan dan fungsional, tetapi karakternya masih "template":

- **10 `gradient()`**, **5 `backdrop-filter`**, **7 `blur()`** —larangan visual brief.
- **23 `box-shadow`** dengan 4 offset-Y berbeda untuk elevasi yang sama.
- **28 nilai `border-radius`** berbeda (4, 6, 8, 9, 10, 11, 12, 14, 16, 18, 20, 30, 50%).
- Palet lama (`#6D0808`, `#eeeada`, `#fbfaf4`, `#261b19`, `#655955`) tidak sesuai brief.
- Teks 8px dan 10px di beberapa tempat; 10 nilai font-size berbeda untuk body.
- `.about-layout` tidak pernah punya `display:grid` → About + FAQ menumpuk
  selebar 1180px di semua ukuran layar, aturan `gap` mati.
- Tiga lebar konten berbeda (1180px vs 1440px) → tepi konten melompat 90px.
- Judul hero 59px di tablet tapi 56px di desktop; aturan 44px/38px mati.
- Tombol sekunder hero nyaris tak terlihat (teks gelap di atas foto gelap).
- Mockup HP terpotong di sisi kanan; chip filter menimpa layar mockup.
- Kartu melayang menutupi judul aplikasi di dalam mockup.
- Grid `1fr` mengikuti min-content → track bisa melebihi viewport.
- Font: DM Sans (bukan pilihan brief).
- 20+ class CSS mati (`.phones-stack`, `.feedback-link`, `.hero h1 span`, dll).
- `<header>`/`<footer>` berada di dalam `<main>` → landmark tidak terbaca.
- Elemen hitam berulang di sisi kanan pada screenshot = **widget ekstensi
  browser**, bukan bagian website (0 script pihak ketiga, 0 elemen fixed hitam).

## 2. Daftar masalah utama & perbaikannya

| # | Masalah | Perbaikan |
|---|---|---|
| 1 | Gradient, glassmorphism, blur | Semua dihapus; overlay hero jadi maroon **solid** |
| 2 | 23 shadow, 28 radius | 1 shadow tipis (`--shadow-1`) + shadow modal + shadow tombol WA; radius 8/10/12/14/pill |
| 3 | Palet tidak sesuai brief | 8 token persis sesuai brief; `--maroon` tetap mengikuti brand color dari dashboard, `--maroon-soft` diturunkan otomatis (`color-mix`) |
| 4 | Teks 8px/10px | Minimum 12px; skala: hero 52/46/clamp(32-38), section 30/26, kartu 16, body 15, nav 14 |
| 5 | Font DM Sans | Plus Jakarta Sans (bawaan `next/font`, tanpa dependency baru) |
| 6 | `.about-layout` bukan grid | `display:grid` + 2 kolom → 1 kolom di mobile |
| 7 | 3 lebar konten | Semua 1160px, padding 48px |
| 8 | Judul hero membesar di tablet | Skala monoton 52 → 46 → clamp(32-38) |
| 9 | Tombol sekunder hero tak terlihat | `.hero .outline-button` memakai border & teks terang |
| 10 | Mockup terpotong | Kolom visual 420px, mockup 320px, tilt device masuk frame |
| 11 | Chip filter menimpa layar | Dipindah ke bawah mockup, satu baris |
| 12 | Kartu melayang menutupi mockup | Dipindah ke sudut kosong gambar (kiri-atas & kanan-bawah) |
| 13 | Grid `1fr`-follow-min-content | Semua grid `minmax(0,1fr)` |
| 14 | Duplikasi baris info di mobile | Baris spesifikasi disembunyikan, badge statis memuat isi kartu melayang (bukan duplikat) → tidak ada info hilang |
| 15 | Badge "Aktif" di kartu langkah | Dihapus (brief: "Hilangkan badge status yang tidak dibutuhkan") |
| 16 | Daftar pemilik terlihat seperti tabel | Diubah jadi timeline bernomor |
| 17 | `<header>`/`<footer>` di dalam `<main>` | Dipindahkan keluar → landmark `banner` & `contentinfo` |
| 18 | 3 `<nav>` tanpa nama | Masing-masing diberi `aria-label` berbeda |
| 19 | Modal tanpa semantik dialog | `role="dialog"` + `aria-modal` + label + tombol Escape + overlay bisa digulir |
| 20 | 20+ class CSS mati | Dihapus |

## 3. File yang diubah

**Landing Page**
- `app/globals.css` — design system ditulis ulang (token, tipografi, spacing,
  komponen, responsive, a11y).
- `app/landing-client.tsx` — baris informasi hero, badge statis, kartu langkah,
  warna brand, fokus, navigasi, modal, footer, tombol WhatsApp.
- `app/layout.tsx` — font Plus Jakarta Sans.
- `lib/landing-config.ts` — default versi/ukuran/URL APK sesuai rilis 1.1.1.

**Backend (FastAPI)**
- `app/admin_settings.py` — pembacaan selalu dari store durable (fix cache
  basi per-instance), payload memakai nilai hasil pembacaan.
- `tests/test_settings_freshness.py` (baru) — 3 tes mengunci perilaku freshness.
- `tests/test_health.py` — mock konfigurasi di modul settings.

**Dokumen**
- `docs/LANDING_UI_AUDIT.md`, `docs/LANDING_REDESIGN_REPORT.md` (berkas ini).

## 4. Perubahan desain yang diimplementasikan

- **Warna solid**: overlay hero `rgba(58,9,11,.66)` di atas foto landedscape
  Pekanbaru; section bergantian bone/cream; CTA penutup maroon solid.
- **Tipografi**: Plus Jakarta Sans, hierarki h1 (satu) → h2 (delapan) → h3
  kartu, line-height 1.16/1.65, tracking -.03em pada judul.
- **Komponen seragam**: tombol utama (maroon solid) & sekunder (outline),
  kartu fitur & kepercayaan (putih, border tipis, radius 12, tanpa shadow berat),
  icon container 40px radius 10px, accordion FAQ, heading section,
  tombol WhatsApp (hijau, radius pill, icon-only di mobile).
- **Spacing terukur**: konten 1160px, section 80/56px, gap kartu 18px,
  padding kartu 24px, jarak judul-ke-deskripsi 12px.
- **Hero**: mockup tidak lagi menutupi headline/CTA; chip filter satu baris di
  bawah mockup; informasi pendukung ringkas dan tidak bertumpuk.
- **Aksesibilitas**: skip link, focus-visible global, `prefers-reduced-motion`,
  landmark benar, `aria-pressed` pada chip & langkah, `aria-expanded` pada menu,
  dialog semantik, target sentuh ≥44px, kontras teks memenuhi AA.

## 5. Fitur yang diuji

| Fitur | Hasil |
|---|---|
| Navigasi antarsection | 5/5 tautan menuju section yang benar |
| Download APK | `/releases/CariKostKita-v1.1.1-release.apk` → 200, 3,34 MB, SHA-256 `5513ED94…` cocok dengan build |
| Tombol WhatsApp | `wa.me/6281270008899` dengan pesan yang benar (2 varian: pengguna & pemilik) |
| FAQ accordion | Buka/tutup per item, jawaban tidak terpotong |
| Panduan keamanan Android | Modal terbuka dari hero & section install, ditutup dengan Escape |
| Chip filter mockup | Mengganti mockup heroine (semua/putri/putra/campur) |
| Pengaturan dari dashboard | Perubahan CMS tampil di landing tanpa reload (realtime + fallback polling) |
| Rilis & unduhan | APK v1.1.1 terpasang di GitHub Release + served Landing |

## 6. Lint, type-check, dan build

```
Landing Page : npm run build            -> Compiled successfully (type-check ikut)
Admin-Gue    : npm run build            -> Compiled successfully
FastAPI      : pytest                   -> 137 passed
Android      : gradlew assembleRelease   -> BUILD SUCCESSFUL (32 unit test)
Guard        : npm run verify:contract  -> 4 berkas lolos
```

Pemeriksaan visual otomatis (Chrome DevTools Protocol, emulasi perangkat
sebenarnya) pada 5 viewport:

| Viewport | scrollWidth | Elemen overflow |
|---|---|---|
| 375 | 375 | 0 |
| 430 | 430 | 0 |
| 768 | 768 | 0 |
| 1280 | 1280 | 0 |
| 1440 | 1440 | 0 |

## 7. Masalah yang masih tersisa

1. **Migration Supabase belum dijalankan** — `supabase_landing_settings_revision.sql`
   dan `supabase_admin_kost_delete.sql` masih perlu dijalankan operator.
   Akibatnya `revision` masih 0 dan hapus massal kost yang punya chat masih
   ditolak RLS. Rincian: `docs/PRODUCTION_MIGRATIONS.md`.
2. **Warna brand dari dashboard** memakai nilai hex bebas. Kalau admin memakai
   warna terang, token `--maroon-soft` dan kontras tombol ikut berubah.
   Belum ada validasi kontras di sisi dashboard.
3. **Foto mockup** masih berupa PNG besar (±1 MB). Format WebP/AVIF bisa
   menghemat ±70% bandwidth hero.
4. **Animasi reveal** memakai IntersectionObserver sekali saat mount. Elemen yang
   muncul belakangan (section promo) tidak ikut teranimasi.
5. Belum ada **screenshot regresi** yang tersimpan otomatis di CI.

## 8. Screenshot hasil akhir

Disimpan di `docs/screenshots/` (produksi, 22 Oktober 2026):

| File | Viewport |
|---|---|
| `landing-desktop-1440.png` | 1440 × 4530 (full page) |
| `landing-laptop-1280.png` | 1280 |
| `landing-tablet-768.png` | 768 |
| `landing-mobile-430.png` | 430 |
| `landing-mobile-375.png` | 375 |

## 9. Prinsip akhir

Identitas CariKostKita terjaga: logo, warna maroon, mockup aplikasi asli,
dan karakter "ramah tapi profesional" tetap. Yang berubah adalah eksekusinya —
dariwarna dan tipografi yang berantakan menjadi sistem yang disengaja, dengan
nol gradient, nol glassmorphism, dan nol elemen dekoratif yang mengganggu
informasi.
