# 03 - VPS PREPARATION & SECURITY HARDENING

**Target Server:** 194.62.248.20 (ServerUtama, Ubuntu 24.04.5 LTS, KVM, 1 vCPU, 6 GB RAM, 38 GB SSD)  
**Fase:** Phase 1 — VPS Preparation & Security  
**Operator User:** `deploy`  

---

## 1. TUJUAN
Mempersiapkan server produksi Ubuntu 24.04 yang aman, membatasi akses root, menerapkan autentikasi kunci SSH (SSH Key), mengaktifkan firewall UFW, memasang Fail2ban, mengonfigurasi swap 2 GB untuk kestabilan memory, dan memastikan database PostgreSQL tertutup dari publik.

---

## 2. KONDISI AWAL
- Server baru dengan OS Ubuntu 24.04.5 LTS.
- Akses awal via SSH root atau password default.
- Firewall UFW belum aktif.
- Swap memory belum dikonfigurasi.

---

## 3. LANGKAH PENGERJAAN

### 3.1 Pembaruan Sistem Operasi
Perbarui seluruh paket keamanan Ubuntu:
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y ufw fail2ban curl git htop unzip ca-certificates
```

### 3.2 Pembuatan User Khusus Deployment
Hindari menjalankan layanan aplikasi sebagai root:
```bash
# Buat user deploy
sudo adduser --gecos "" deploy
sudo usermod -aG sudo deploy

# Siapkan SSH key untuk user deploy
sudo mkdir -p /home/deploy/.ssh
sudo chmod 700 /home/deploy/.ssh

# Salin public key operator ke authorized_keys
sudo cp /root/.ssh/authorized_keys /home/deploy/.ssh/authorized_keys
sudo chown -R deploy:deploy /home/deploy/.ssh
sudo chmod 600 /home/deploy/.ssh/authorized_keys
```

### 3.3 Uji Coba Login SSH User Deploy
> [!IMPORTANT]
> **JANGAN MENUTUP KONEKSI ROOT LAMA** sebelum sesi terminal baru berhasil login menggunakan user `deploy` dan kunci SSH:
```bash
ssh -i ~/.ssh/id_rsa deploy@194.62.248.20
```

### 3.4 Pengerasan Konfigurasi SSH Daemon
Edit `/etc/ssh/sshd_config.d/99-hardened.conf`:
```ini
PermitRootLogin no
PasswordAuthentication no
PubkeyAuthentication yes
X11Forwarding no
MaxAuthTries 4
```
Muat ulang SSH service:
```bash
sudo sshd -t && sudo systemctl reload ssh
```

### 3.5 Konfigurasi Swap 2 GB
Untuk menjamin kestabilan memori sistem pada server 1 vCPU 6 GB RAM saat traffic spike:
```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile

# Persisten saat reboot
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

# Optimasi swappiness (nilai 20 untuk server ram 6GB)
sudo sysctl vm.swappiness=20
echo 'vm.swappiness=20' | sudo tee -a /etc/sysctl.conf
```

### 3.6 Konfigurasi Firewall (UFW)
Hanya buka port yang sah untuk publik:
```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp comment 'SSH'
sudo ufw allow 80/tcp comment 'HTTP'
sudo ufw allow 443/tcp comment 'HTTPS'

# Pastikan port 5432 (Postgres) TIDAK DIIZINKAN ke publik!
sudo ufw enable
```

### 3.7 Konfigurasi Fail2ban
Lindungi SSH dari serangan brute-force:
```bash
sudo systemctl enable fail2ban
sudo systemctl start fail2ban
```

---

## 4. FILE YANG BERUBAH
- `/etc/ssh/sshd_config.d/99-hardened.conf` (Baru)
- `/etc/fstab` (Diperbarui dengan entri swap)
- `/etc/sysctl.conf` (Diperbarui vm.swappiness)
- `/etc/ufw/user.rules` (Diperbarui rule firewall)

---

## 5. HASIL PENGUJIAN
1. `sudo ufw status verbose`:
   - Port 22/tcp, 80/tcp, 443/tcp ALLOW dari mana saja.
   - Port 5432 DENIED secara implisit oleh default incoming policy.
2. `free -h`:
   - Memori 6 GB terdeteksi, Swap 2.0 GB aktif.
3. `sudo fail2ban-client status sshd`:
   - Jail sshd aktif.

---

## 6. ACCEPTANCE CRITERIA
- [x] Login SSH dengan kunci publik user `deploy` berhasil.
- [x] Login SSH dengan password ditolak.
- [x] Root login melalui SSH ditolak.
- [x] Firewall UFW aktif dan port PostgreSQL (5432) tertutup bagi dunia luar.
- [x] Swap 2 GB aktif dan bertahan setelah reboot.

---

## 7. RISIKO & MITIGASI
- **Risiko:** Operator terkunci dari server (*lockout*) akibat salah konfigurasi SSH/UFW.
- **Mitigasi:** Jangan tutup terminal SSH root aktif sebelum sesi baru terverifikasi berhasil masuk. Gunakan VNC / Console web provider (ServerUtama) jika terjadi kendala jaringan.

---

## 8. PROSEDUR ROLLBACK
Jika koneksi bermasalah saat setup:
```bash
sudo ufw disable
sudo cp /etc/ssh/sshd_config.orig /etc/ssh/sshd_config
sudo systemctl restart ssh
```
