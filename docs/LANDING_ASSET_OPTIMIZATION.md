# Optimasi Aset Gambar Landing Page

Dokumen ini menjelaskan pemangkasan aset gambar Landing Page: dari PNG
besar menjadi WebP, plus pemisahan aset sumber generator dari aset yang
benar-benar dilayani browser.

## Kondisi sebelum

Folder `Landing Page/public/` berisi 16 berkas, 8,35 MB. Yang besar:

| Berkas | Ukuran | Dipakai? |
| --- | --- | --- |
| `mockup.png` | 1.382 KB | Bukan oleh browser — **masukan** generator (bingkai HP + alpha) |
| `mockup.jpg` | 835 KB | Bukan oleh browser — **masukan** generator (bingkai tanpa alpha) |
| `landmark-pekanbaru.png` | 1.001 KB | Ya — latar hero via CSS |
| `mockup-hero-{semua,campur,putra,putri}.png` | 851–975 KB | Ya — mockup hero (TSX) |
| `mockup-install-1..4.png` | 346–399 KB | Ya — mockup langkah instalasi (TSX) |
| `kost-room-1..4.jpg` | 54–126 KB | Bukan oleh browser — **masukan** generator (foto kamar) |

Dua koreksi penting terhadap audit sebelumnya:

1. `mockup.png` dan `mockup.jpg` **bukan aset mati** — keduanya dibaca
   `scripts/render_all_premium.py` saat composing mockup. Menghapusnya
   akan membuat generator rusak.
2. Aset yang tidak pernah dilayani browser tetap ikut ter-deploy ke
   Vercel karena berada di `public/`.

## Pendekatan

### 1. Pisahkan aset sumber dari aset layanan

Folder baru `Landing Page/assets/` menyimpan seluruh masukan generator:

```
assets/mockup-frame.png     bingkai HP (RGBA)   1.382 KB
assets/mockup-frame.jpg     bingkai HP (RGB)      835 KB
assets/kost-room-1..4.jpg   foto kamar           327 KB
```

Folder ini di luar `public/`, jadi tidak ikut ter-deploy ke produksi dan
tidak bisa diakses lewat URL.

### 2. Generator menulis WebP langsung

`scripts/render_all_premium.py` tidak lagi menulis master PNG. Keluaran
langsung WebP (quality 90, method 6) ke `public/`:

```python
WEBP_QUALITY = 90
cropped_img.save(output_path, "WEBP", quality=WEBP_QUALITY, method=6)
```

Karena mockup bisa di-render ulang kapan saja dari sumbernya, tidak ada
perlu menyimpan master PNG di repo.

### 3. Aset raster lain dikonversi oleh skrip terpisah

`scripts/optimize_images.py` mengonversi foto latar hero:

```bash
python scripts/optimize_images.py            # konversi + hapus PNG
python scripts/optimize_images.py --keep     # konversi, simpan PNG
```

Kualitas dipisah per jenis aset:

| Jenis | Kualitas | Alasan |
| --- | --- | --- |
| Render UI mockup | 90 | Teks kecil harus tetap tajam |
| Foto latar hero | 82 | Di atasnya ada overlay maroon 66%, artefak tidak terlihat |

## Hasil

| | Sebelum | Sesudah |
| --- | --- | --- |
| `public/` | 16 berkas, 8,35 MB | 10 berkas, **1,14 MB** |
| Mockup hero (semua) | 851 KB PNG | 146 KB WebP |
| Mockup hero (putra) | 975 KB PNG | 177 KB WebP |
| Mockup langkah 1 | 346 KB PNG | 68 KB WebP |
| Latar hero | 1.001 KB PNG | 271 KB WebP |
| Beban gambar saat halaman dibuka | 2.198 KB | **485 KB** (−78%) |
| Aset sumber generator | ikut ter-deploy 2,5 MB | tidak ter-deploy |

Total hemat pada `public/`: **87%**.

## Mengapa WebP tanpa fallback PNG

Landing Page sudah memakai CSS modern (`color-mix()`, `aspect-ratio`,
`:focus-visible`) yang butuh Safari 16.2+/Chrome 111+. WebP didukung
Safari 14+/Chrome 32+/Firefox 65+ — jadi **tidak ada browser yang bisa
merender halaman ini tetapi gagal memuat WebP**. Menyimpan PNG sebagai
fallback hanya menambah 6,2 MB tanpa manfaat nyata.

## Aset gambar dalam mockup

Foto stok yang dipakai di dalam mockup hero tidak konsisten: satu **ruang
tamu mewah** (bukan kamar kost), satu **kursi kuning** yang clash dengan
palet, dan satu foto dengan **dinding kosong** besar di sisi kanan.
Rasio gambarnya juga tidak pas untuk banner kartu, sehingga subjeknya
terpotong.

Semuanya diganti **ilustrasi kamar kost datar** yang digambar sendiri
(`Landing Page/scripts/render_room_photos.py`):

- enam kamar, satu untuk tiap kartu di keempat kategori, jadi tidak ada
  foto yang sama muncul dua kali;
- rasio gambarnya persis 1920×740 (2,59:1) — sama dengan banner kartu
  960×370, jadi tidak ada yang terpotong;
- warna solid sesuai palet Landing Page, tanpa gradien, sesuai brief
  desain; gaya datar supaya serasi dengan UI mockup yang juga datar;
- lencana "KOST PUTRI" / "KOST PUTRA" memakai warna yang selaras dengan
  kamar di bawahnya.

Lencana rating (mis. "4.9 (48)") diberi garis tepi karena lencana putih
hilang saat fotonya berlatar terang.

### Perbaikan mockup langkah instalasi

| Masalah | Perbaikan |
| --- | --- |
| Langkah 2 **hitam total** | Scrim gelap ditulis dengan `draw.rectangle` pada kanvas RGBA, yang **menimpa** piksel (alpha jadi 85) alih-alih mencampur. Scrim kini memakai `Image.alpha_composite`, dan latar dibuat berupa halaman unduhan di browser. |
| Nav bar aplikasi muncul di layar sistem | Langkah 1–4 adalah layar browser/sistem, aplikasi belum terbuka. Nav bar aplikasi dihapus dari keempatnya. |
| Kilau kaca memotong progress bar & tombol jadi dua warna | Mask sheen di-hard-clip sehingga batasnya garis tajam. Mask kini di-blur (GaussianBlur 26) supaya transisi seperti pantulan kaca yang wajar. |
| Sisa sudut address bar tampak sebagai garis samar di kiri atas | Address bar dimulai dari luar kanvas sehingga tepi kirinya terpotong mask layar, seperti address bar browser sungguhan. |

## Verifikasi

```bash
cd "Landing Page"
npm run build                # harus "Compiled successfully"
npm run render:mockups       # merender ulang 8 mockup WebP
npm run verify:encoding      # penjaga karakter CJK
```

Pemeriksaan manual via Chrome DevTools Protocol:

- seluruh respons gambar `200`, tidak ada `404`;
- mengganti kategori hero memuat `mockup-hero-<kategori>.webp`;
- mengganti langkah instalasi memuat `mockup-install-<n>.webp`;
- channel alfa WebP tetap kosong di luar bingkai HP (bukan kotak hitam).

## Catatan

- Format WebP **tidak** mengubah tampilan: mockup 990×1780 hanya
  ditampilkan 320×576 piksel CSS (di-downscale ~3×), sehingga selisih
  kualitas pada ukuran tampil tidak terlihat.
- Kalau nanti muncul aset raster baru, jalankan
  `python scripts/optimize_images.py` dan tambahkan nama berkasnya ke
  `ASSETS` di skrip itu beserta kualitasnya.
- Android tidak ikut terpengaruh: gambar di dalam APK hanya 307 KB
  (yang besar adalah `classes.dex` dan `resources.arsc`).
