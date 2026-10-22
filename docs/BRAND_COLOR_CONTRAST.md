# Validasi Kontras Warna Brand

Dokumen ini menjelaskan fitur validasi kontras (WCAG 2.1) untuk warna aksen
brand, yang ditambahkan pada Dashboard Admin.

## Masalah

Warna aksen brand (`brand_color` / `brandColor`) pada Landing Page dipakai
di dua konteks sekaligus:

1. **Sebagai latar** tombol CTA, dengan teks putih di atasnya.
2. **Sebagai warna teks** aksen di halaman (latar `--bone`) dan di seksi
   cream (latar `--cream`).

Karena satu warna dipakai untuk dua konteks, warna yang "terlihat bagus"
tapi terlalu terang akan membuat teks tombol atau teks aksen nyaris tak
terbaca. Sebelumnya Dashboard Admin hanya memberi `input[type=color]` tanpa
umpan balik apa pun, dan server menerima hex apa pun.

## Solusi

Validasi dilakukan di dua lapis: **antarmuka** (sebelum menyimpan) dan
**server** (menolak request yang tidak lolos, termasuk request dari luar
Dashboard Admin).

### 1. Lapis antarmuka — `Admin-Gue/components/BrandColorField.jsx`

| Bagian | Isi |
| --- | --- |
| Pemilih warna | `input[type=color]` + input hex (sama seperti sebelumnya) |
| Pratinjau nyata | Tombol CTA (latar brand + teks putih), tombol sekunder (garis brand), dan teks aksen di tiap latar |
| Pemeriksaan kontras | Rasio `x.xx:1` + grade AA/AAA untuk setiap latar wajib |
| Peringatan | Menampilkan rasio terendah, alasan, dan tombol satu-klik "Pakai warna aman terdekat" |
| Palet aman | 10 warna yang sudah lolos WCAG AA, klik untuk memakai |

Latar yang diperiksa:

| Kunci | Warna | Konteks |
| --- | --- | --- |
| `white` | `#FFFFFF` | Teks putih di atas tombol CTA |
| `bone` | `#FCFAF5` | Teks brand di halaman utama |
| `cream` | `#F2EDDF` | Teks brand di seksi cream |
| `soft` | turunan 9% brand + 91% putih | Teks brand di atas `--maroon-soft` |

Latar `soft` ikut dihitung karena warnanya ikut berubah saat warna brand
diganti (CSS `color-mix(in srgb, var(--maroon) 9%, #FFFFFF)`).

### 2. Lapis server — `app/brand_color.py`

Endpoint `PATCH /api/v1/admin/settings` menolak warna yang tidak lolos:

| Kondisi | Status | `code` |
| --- | --- | --- |
| Hex tidak valid (mis. `bukan-warna`) | 422 | `INVALID_BRAND_COLOR` |
| Kontras < 4.5:1 di salah satu latar | 422 | `BRAND_COLOR_CONTRAST_FAILED` |
| Lolos | 200 | — |

Contoh respons 422:

```json
{
  "detail": "Warna aksen brand #FFFF00 hanya punya kontras 1.03:1 terhadap \"Teks brand di halaman\". Minimal 4.5:1 (WCAG AA) agar teks aksen dan tombol CTA tetap terbaca. Warna aman terdekat: #7C2D12 (Terakota tua).",
  "code": "BRAND_COLOR_CONTRAST_FAILED"
}
```

Warna yang lolos disimpan dalam bentuk kanonik `#RRGGBB` (huruf besar).

### Palet aman

Semua warna di bawah ini punya kontras **≥ 7.8:1** terhadap keempat latar
(walau syarat minimum hanya 4.5:1), jadi semuanya lolos grade AAA.

| Hex | Nama |
| --- | --- |
| `#6D0808` | Maroon Brand (bawaan Dashboard) |
| `#790F13` | Maroon Landing (bawaan Landing Page) |
| `#3A090B` | Maroon Deep |
| `#8C1C22` | Merah bata tua |
| `#1F3A5F` | Biru navy |
| `#0F3D2E` | Hijau hutan |
| `#4A1D5E` | Ungu plum |
| `#7C2D12` | Terakota tua |
| `#1D3557` | Biru indigo |
| `#134E4A` | Teal tua |

## Konsistensi dua bahasa

Perhitungan WCAG diimplementasikan dua kali:

- `Admin-Gue/lib/color-contrast.js` (browser)
- `app/brand_color.py` (server)

Keduanya harus menghasilkan rasio yang persis sama, kalau tidak satu sisi
akan menerima warna yang ditolak sisi lain. Jaring pengaman:

- `tests/test_brand_color_parity.py` — membandingkan checksum rasio
  terhadap nilai yang sudah dikunci.
- `Admin-Gue/scripts/verify-contrast.mjs` (`npm run verify:contrast`) —
  mencetak checksum yang sama dari sisi JavaScript.

Kalau salah satu implementasi berubah, salah satu dari dua pemeriksaan ini
akan gagal.

## Perintah verifikasi

```bash
# Backend
python -m pytest tests/test_brand_color.py tests/test_brand_color_parity.py \
    tests/test_admin_settings_brand_color.py -q

# Dashboard Admin
cd "Admin-Gue"
npm run verify:contrast     # palet aman & checksum kontras
npm run verify:encoding     # penjaga karakter CJK tak terduga
npm run build

# Landing Page
cd "Landing Page"
npm run verify:encoding
npm run build
```

## Catatan pemeliharaan

- Menambah warna baru ke palet aman: tambahkan ke `SAFE_BRAND_PALETTE`
  (JS) dan `SAFE_BRAND_PALETTE` (Python), lalu **kunci ulang** checksum di
  `tests/test_brand_color_parity.py` dan jalankan `npm run verify:contrast`
  untuk memastikan kedua sisi masih sama.
- Semua pengukuran memakai ambang **4.5:1** (WCAG AA untuk teks normal).
  Varian "large text" (3:1) sengaja tidak dipakai untuk penilaian warna
  brand karena teks aksen bisa muncul dalam ukuran kecil.
