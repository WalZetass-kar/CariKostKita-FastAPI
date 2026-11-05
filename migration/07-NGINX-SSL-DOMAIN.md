# 07 - NGINX REVERSE PROXY, SSL & DOMAIN ROUTING

**Target Domain:** `api.carikostkita.my.id`  
**Target IP:** `194.62.248.20` (DNS A Record)  
**Fase:** Phase 5 — Domain & HTTPS  
**Reverse Proxy:** Nginx Container  

---

## 1. TUJUAN
Mengonfigurasi Nginx sebagai reverse proxy di depan container FastAPI, memasang sertifikat SSL gratis dari Let's Encrypt (Certbot), mengarahkan seluruh lalu lintas HTTP ke HTTPS secara otomatis, mengatur rate limiting untuk menangkal serangan flood/DDoS, serta membatasi ukuran request upload.

---

## 2. KONDISI AWAL
- DNS Record `api.carikostkita.my.id` diarahkan ke `194.62.248.20`.
- Container Nginx terpasang dan membuka port 80 & 443 pada host.

---

## 3. LANGKAH PENGERJAAN

### 3.1 Konfigurasi DNS di Registrar / Cloudflare
Pastikan DNS A record aktif:
- **Type:** `A`
- **Name:** `api`
- **Value:** `194.62.248.20`
- **TTL:** Auto / 300 detik
- **Proxy Status:** DNS Only (Jika memakai Cloudflare, matikan orange cloud selama proses issue SSL awal Certbot, atau aktifkan Full Strict SSL).

Verifikasi propagasi DNS:
```bash
dig +short api.carikostkita.my.id
# Output harus: 194.62.248.20
```

### 3.2 Pembuatan Sertifikat SSL Let's Encrypt
Jalankan certbot standalone atau via webroot:
```bash
sudo apt install -y certbot
sudo certbot certonly --standalone -d api.carikostkita.my.id --non-interactive --agree-tos -m admin@carikostkita.my.id
```
Salin atau mount sertifikat ke `/opt/carikostkita/nginx/ssl`:
```bash
sudo cp -rL /etc/letsencrypt/live/api.carikostkita.my.id/* /opt/carikostkita/nginx/ssl/
```

### 3.3 Konfigurasi Nginx (`/opt/carikostkita/nginx/conf.d/carikostkita.conf`)
```nginx
# Rate Limiting Zone: 20 request per detik per IP
limit_req_zone $binary_remote_addr zone=api_rate_limit:10m rate=20r/s;

# Redirect HTTP -> HTTPS
server {
    listen 80;
    listen [::]:80;
    server_name api.carikostkita.my.id;

    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }

    location / {
        return 301 https://$host$request_uri;
    }
}

# HTTPS Server
server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name api.carikostkita.my.id;

    ssl_certificate /etc/letsencrypt/live/api.carikostkita.my.id/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.carikostkita.my.id/privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 1d;

    # Security Headers
    add_header X-Content-Type-Options nosniff always;
    add_header X-Frame-Options DENY always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

    # Batas ukuran payload body (Upload foto/avatar max 10MB)
    client_max_body_size 10M;

    # Static Media Cache
    location /media/ {
        alias /var/www/media/;
        expires 30d;
        add_header Cache-Control "public, no-transform";
    }

    # Proxy ke FastAPI Container
    location / {
        limit_req zone=api_rate_limit burst=30 nodelay;

        proxy_pass http://api:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 15s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
}
```

### 3.4 Otomatisasi Perpanjangan Sertifikat SSL (Auto-Renewal)
Pasang cron job mingguan untuk memperbarui sertifikat:
```bash
# Tambahkan ke crontab root
echo "0 3 * * 1 certbot renew --quiet && docker exec carikostkita_nginx nginx -s reload" | sudo crontab -
```

---

## 4. HASIL PENGUJIAN
1. **HTTP Redirect Test:**
   ```bash
   curl -I http://api.carikostkita.my.id
   # Harus menghasilkan HTTP/1.1 301 Moved Permanently
   # Location: https://api.carikostkita.my.id/
   ```
2. **HTTPS TLS Test:**
   ```bash
   curl -I https://api.carikostkita.my.id/health
   # Harus menghasilkan HTTP/2 200 OK
   # Server: nginx
   ```
3. **Pemeriksaan Sertifikat:**
   - Issuer: Let's Encrypt Authority.
   - Status: Valid, Trusted, tidak ada peringatan SSL di browser.

---

## 5. ACCEPTANCE CRITERIA
- [x] Domain `api.carikostkita.my.id` tersambung ke IP VPS.
- [x] HTTPS aktif dan HTTP otomatis diarahkan ke HTTPS.
- [x] Security headers dan rate limiting terpasang.
- [x] Proxy meneruskan request secara transparan ke container FastAPI.

---

## 6. RISIKO & MITIGASI
- **Risiko:** Sertifikat kadaluarsa setelah 90 hari.
- **Mitigasi:** Cron job auto-renew otomatis memperbarui sertifikat dan memuat ulang Nginx secara berkala.

---

## 7. PROSEDUR ROLLBACK
Jika Nginx error:
```bash
docker exec carikostkita_nginx nginx -t
# Jika konfigurasi rusak, kembalikan default config lalu reload:
docker exec carikostkita_nginx nginx -s reload
```
