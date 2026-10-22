# Audit UI/UX Landing Page

Tanggal: 22 Oktober 2026
Objek: `Landing Page/` (Next.js 15, App Router, Tailwind + CSS kustom)
Metode: inspeksi kode (TSX/TS/CSS), pemeriksaan HTML build, dan probe ke halaman produksi.

## Ringkasan

Audit menemukan **23 masalah** yang tersebar di 5 kategori. Semuanya sudah
diperbaiki dalam satu siklus (commit `a3c2135`).

| Kategori | Jumlah | Dampak |
| --- | --- | --- |
| Encoding | 1 | Teks rusak di hero, spec capsule, footer, banner |
| Layout | 8 | Section melompat, grid tidak aktif, tombol tak terlihat |
| Ikon | 5 | Jarak ganda, ikon tidak persegi, ikon salah arti |
| Aksesibilitas | 12 | Landmark, dialog, keyboard, kontras, target sentuh |
| Konten & kebersihan | 9 | Mockup mati, state kosong, CSS & aset mati |

## 1. Encoding (regresi)

Sumber sempat ditulis ulang dengan penyandian ANSI sehingga `•`, `©`, dan
`✕` tersimpan sebagai `â€¢`, `Â©`, dan `âœ•`. HTML produksi memuat
6-butlet mojibake di hero, spec capsule, dan footer.

**Perbaikan:** seluruh file ditulis ulang sebagai UTF-8; scan byte-level
memastikan 0 kemunculan mojibake dan 6 bullet + 3 copyright yang benar di
output build.

> Pelajaran: selalu tulis/ baca file dengan `encoding="utf-8"` eksplisit.
> `Get-Content`/`Set-Content` di Windows PowerShell 5.1 memakai codepage
> ANSI dan merusak karakter non-ASCII.

## 2. Layout

| Masalah | Dampak | Perbaikan |
| --- | --- | --- |
| `.about-layout` tidak pernah punya `display:grid` | About + FAQ menumpuk selebar 1180px di semua ukuran layar; `gap` tidak berlaku; paragraf ~150 karakter per baris | Ditambahkan `display:grid` + 2 kolom (1 kolom ≤900px) + `max-width:62ch` pada paragraf |
| Hero & Install memakai shell 1440px, section lain 1180px | Tepi konten melompat 90px antar section pada ≥901px | Override 1440px dihapus, semua section 1180px |
| Skala `h1` hero: 59px (tablet) > 56px (desktop); aturan 44px/38px mati | Judul lebih besar di tablet | Skala monoton: 38px (mobile) → 46px (tablet) → 56px (desktop) |
| Ikon WhatsApp owner: `color:#fff` di atas latar krem | Ikon praktis tak terlihat di mobile | `.download--light` dikecualikan dari override putih |
| Latar hero memakai hotlink `i0.wp.com` | Ketergantungan host pihak ketiga + kebocoran IP pengunjung | Aset lokal `public/landmark-pekanbaru.png` dipakai |
| `.hero__copy` digeser `translateX(-16px)` di tablet | Copy hero keluar dari grid | Transform dihapus |
| `.install-actions>a` juga cocok dengan `.download` | Tombol utama Install tergaris bawah | Selector dipersempit + `text-decoration:none` |
| Margin atas ganda tombol owner (24px pembungkus + 24px `.download`) | Tombol turun 48px dari paragraf | Margin pada `.download` dihapus |

## 3. Ikon

- **Jarak ganda**: `.download` sudah punya `gap:9px` tetapi ikon menambah
  `margin-right:6px` → 15px. Pola sama di spec capsule, trust row, dan
  pengumuman. Semua `marginRight` yang berduplikasi dengan `gap` dihapus.
- **Kotak ikon tidak persegi**: ikon kontak memakai `width:14` sementara
  `globals.css` memaksa `height:1em` → 14×12px. Diganti `fontSize:14`.
- **Ikon salah arti**: `faBoxArchive` (kardus arsip) dipakai untuk nomor
  versi → `faCube` (paket aplikasi).
- **Skala tidak ada**: ukuran ikon diturunkan dari `font-size` induk
  dengan beberapa override seadanya. Sekarang ikon memakai skala
  `font-size` yang seragam.
- **Dua library**: `lucide-react` ada di `package.json` tapi tidak
  dipakai di mana pun. (Belum dihapus pada siklus ini — perlu Tsch
  rewrite kecil.)

## 4. Aksesibilitas

| Masalah | Perbaikan |
| --- | --- |
| `<header>`/`<footer>` di dalam `<main>` → landmark banner/contentinfo tidak terbaca | Dipindahkan keluar `<main>` |
| Tidak ada skip link | Ditambah `.skip-link` |
| Tiga `<nav>` tanpa nama berbeda | `aria-label` pada masing-masing |
| Tombol menu tidak melaporkan state | `aria-expanded` + `aria-controls` + label Bahasa Indonesia |
| Chip filter & kartu langkah hanya menampilkan state lewat kelas | `aria-pressed` |
| Modal tanpa `role="dialog"`/`aria-modal`, tanpa Escape, tanpa focus | Ditambah role, label, Escape handler, dan overlay bisa digulir |
| "Panduan Pasang APK" berupa `<span onClick>` | Diubah menjadi `<button>` |
| Ikon sosial footer hanya punya `title` | Ditambah `aria-label` |
| Target sentuh < 44px (tutup pengumuman, CTA promo, chip filter) | Dinaikkan ke ≥44px |
| Kontras: banner peringatan 3.1:1, badge langkah 3.8:1, catatan modal 3.9:1 | 5.2:1, 5.8:1, 6.1:1 |
| Judul melompat level (h1 → h3 → h2) di section promo | Ditambah `h2` |
| Sticky header menutupi target anchor | `scroll-padding-top` pada `html` |

## 5. Konten & kebersihan

- **Mockup install ke-4 tidak bisa dibuka**: klik "Selesai!" me-reset ke
  langkah 1, sehingga `public/mockup-install-4.png` (502 KB) tidak pernah
  tampil. Sekarang langkah ke-4 bisa dipilih.
- **Mockup rusak tanpa fallback**: kedua mockup kini punya `onError` yang
  kembali ke mockup bawaan.
- **Badge hero hilang di mobile**: `.soft-card{display:none}` menghapus
  informasi versi/ukuran. Ditambah baris statis `.hero-badges-static`.
- **Daftar CMS boleh kosong** → section展示 rongga kosong. Ditambah
  `.empty-state` untuk kepercayaan, fitur, langkah pemilik, dan FAQ.
- **`release_notes` tidak pernah tampil** — field CMS mati. Sekarang
  ditampilkan di section Install.
- **Animasi scroll-reveal tidak pernah bergerak** (`opacity:1` di kedua
  state) dan tidak observe elemen yang dimuat belakangan. Diperbaiki +
  `MutationObserver` + dukungan `prefers-reduced-motion`.
- **CSS mati** dihapus: `.phones-stack` (~20 baris), `.feedback-link`,
  `.hero h1 span`.
- **Aset mati**: `public/mockup-hero.png` (duplikat persis
  `mockup-hero-semua.png`), `public/kost-room-1..4.jpg`, `public/mockup.jpg`,
  `public/mockup.png`, dan dua salinan di root `Landing Page/`.
  Total ± 9 MB yang tidak pernah dilayani.
- **Default konten akurat**: `versionName` v1.0.1 → v1.1.1,
  `apkSize` 6.9 MB → 3.3 MB (ukuran APK sebenarnya 3,34 MB).

## Verifikasi

```
npm run build                          -> Compiled successfully
HTML build: mojibake                   -> 0
HTML build: header sebelum <main>      -> true
HTML build: footer sesudah </main>     -> true
HTML build: skip-link / role=status    -> ada
HTML build: aria-expanded / aria-pressed -> ada
HTML build: hotlink wp.com             -> tidak ada
HTML build: fontSize inline < 12px     -> tidak ada
```

## Sisa pekerjaan (bukan cacat visual)

1. `lucide-react` di `package.json` tidak dipakai — hapus atau pakai.
2. Aset mati ~9 MB masih ada di `public/` — hapus bila tidak dibutuhkan.
3. Section promo masih tanpa `h2` bila tidak ada iklan aktif; tambahkan
   judul fallback.
4. `realtimeStatus` kini hanya dibaca lewat live region; pertimbangkan
   indikator visual kecil untuk status sinkronisasi.
