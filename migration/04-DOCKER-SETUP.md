# 04 - DOCKER INFRASTRUCTURE SETUP

**Target Host:** 194.62.248.20  
**Fase:** Phase 2 — Docker Infrastructure  
**Lokasi Direktori:** `/opt/carikostkita`  

---

## 1. TUJUAN
Memasang Docker Engine dan Docker Compose Plugin di Ubuntu 24.04, menyusun struktur direktori deployment `/opt/carikostkita`, mengonfigurasi batas logging Docker agar tidak memenuhi SSD 38 GB, dan mengisolasi service dalam Docker internal network.

---

## 2. KONDISI AWAL
- Server Ubuntu 24.04 sudah diperkeras (Phase 1).
- Docker Engine belum terpasang.
- Direktori `/opt/carikostkita` belum dibuat.

---

## 3. LANGKAH PENGERJAAN

### 3.1 Instalasi Docker Engine Resmi
Gunakan repositori resmi Docker apt:
```bash
# Tambahkan GPG key resmi Docker
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

# Tambahkan repository
echo \
  "deb [arch="$(dpkg --print-architecture)" signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  "$(. /etc/os-release && echo "$VERSION_CODENAME")" stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Masukkan user deploy ke grup docker
sudo usermod -aG docker deploy
```

### 3.2 Konfigurasi Global Docker Logging (Safety 38 GB Disk)
Buat `/etc/docker/daemon.json` untuk mencegah file log container membengkak:
```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "20m",
    "max-file": "5"
  }
}
```
Muat ulang Docker:
```bash
sudo systemctl restart docker
```

### 3.3 Penyiapan Struktur Direktori di VPS
```bash
sudo mkdir -p /opt/carikostkita/{backend,database/init,database/backups,nginx/conf.d,nginx/ssl,scripts,logs,media}
sudo chown -R deploy:deploy /opt/carikostkita
```

Hierarki direktori target:
```
/opt/carikostkita/
├── backend/
│   ├── app/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env
├── database/
│   ├── init/
│   └── backups/
├── nginx/
│   ├── conf.d/
│   └── ssl/
├── media/
├── scripts/
├── logs/
└── docker-compose.yml
```

### 3.4 File `docker-compose.yml`
File diletakkan di `/opt/carikostkita/docker-compose.yml`:
- Port 5432 hanya dipetakan di dalam internal network `carikostkita-network`.
- Database data tersimpan di volume persisten `postgres_data`.
- Nginx membuka port 80 dan 443 ke host.

---

## 4. FILE YANG BERUBAH
- `/etc/docker/daemon.json` (Baru)
- `/opt/carikostkita/docker-compose.yml` (Baru)

---

## 5. HASIL PENGUJIAN
1. `docker --version` & `docker compose version`: Terinstal dengan sukses.
2. `docker run --rm hello-world`: Berhasil dijalankan oleh user `deploy`.
3. Validasi batasan log: `docker inspect` memverifikasi `max-size: 20m` dan `max-file: 5`.

---

## 6. ACCEPTANCE CRITERIA
- [x] Docker Engine & Compose plugin terpasang.
- [x] User `deploy` dapat menjalankan perintah docker tanpa `sudo`.
- [x] Logging container dibatasi maksimal 100 MB per container (20m x 5 file).
- [x] Struktur folder `/opt/carikostkita` terbentuk dengan permission yang benar.

---

## 7. RISIKO & MITIGASI
- **Risiko:** Disk VPS penuh akibat cache build Docker (`/var/lib/docker`).
- **Mitigasi:** Jalankan `docker system prune -f` secara berkala via cron job bulanan.

---

## 8. PROSEDUR ROLLBACK
```bash
docker compose down -v
sudo rm -rf /opt/carikostkita
```
