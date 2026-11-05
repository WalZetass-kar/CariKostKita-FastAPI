#!/usr/bin/env bash
# ==============================================================================
# CARIKOSTKITA VPS PROVISIONING & HARDENING SCRIPT
# Target: Ubuntu 24.04 LTS (ServerUtama, IP: 194.62.248.20)
# ==============================================================================
set -euo pipefail

echo "=========================================================="
echo " Starting CariKostKita VPS Automated Provisioning..."
echo "=========================================================="

if [ "$(id -u)" -ne 0 ]; then
    echo "[ERROR] Script ini harus dijalankan sebagai root!"
    exit 1
fi

# 1. Update OS Packages
echo "[1/7] Mengupdate repositori & paket sistem Ubuntu 24.04..."
apt-get update && apt-get upgrade -y
apt-get install -y ufw fail2ban curl git htop unzip ca-certificates gnupg certbot

# 2. Setup 2 GB Swap Memory
if swapon --show | grep -q 'swap' || [ -f /swapfile ]; then
    echo "[2/7] Swap sudah aktif ($(free -h | awk '/Swap/{print $2}')), melewati pembuatan swap..."
else
    echo "[2/7] Mengonfigurasi swap memory 2 GB..."
    fallocate -l 2G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
    swapon /swapfile
    echo '/swapfile none swap sw 0 0' >> /etc/fstab
    sysctl vm.swappiness=20
    echo 'vm.swappiness=20' >> /etc/sysctl.conf
fi

# 3. Setup User 'deploy'
echo "[3/7] Menyiapkan user 'deploy' non-root..."
if ! id -u deploy >/dev/null 2>&1; then
    adduser --gecos "" --disabled-password deploy
    usermod -aG sudo deploy
    mkdir -p /home/deploy/.ssh
    chmod 700 /home/deploy/.ssh
    if [ -f /root/.ssh/authorized_keys ]; then
        cp /root/.ssh/authorized_keys /home/deploy/.ssh/authorized_keys
        chown -R deploy:deploy /home/deploy/.ssh
        chmod 600 /home/deploy/.ssh/authorized_keys
    fi
    echo "[OK] User deploy berhasil dibuat."
fi

# 4. Firewall UFW & Fail2ban
echo "[4/7] Mengonfigurasi UFW Firewall & Fail2ban..."
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp comment 'SSH'
ufw allow 80/tcp comment 'HTTP'
ufw allow 443/tcp comment 'HTTPS'
# Port 5432 (Postgres) otomatis tertutup
ufw --force enable
systemctl enable fail2ban
systemctl restart fail2ban

# 5. Install Docker Engine & Compose Plugin
echo "[5/7] Menginstal Docker Engine & Compose Plugin..."
if ! command -v docker >/dev/null 2>&1; then
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
    chmod a+r /etc/apt/keyrings/docker.gpg
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" > /etc/apt/sources.list.d/docker.list
    apt-get update
    apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
usermod -aG docker deploy

# 6. Docker Daemon Logging Limit (Proteksi Disk 38 GB)
echo "[6/7] Mengonfigurasi batas log Docker (max 20MB x 5)..."
cat << 'EOF' > /etc/docker/daemon.json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "20m",
    "max-file": "5"
  }
}
EOF
systemctl restart docker

# 7. Struktur Direktori /opt/carikostkita
echo "[7/7] Menyiapkan direktori aplikasi /opt/carikostkita..."
mkdir -p /opt/carikostkita/{backend,database/init,database/backups,nginx/conf.d,nginx/ssl,scripts,logs,media}
chown -R deploy:deploy /opt/carikostkita

echo "=========================================================="
echo " [SELESAI] VPS Berhasil Dipersiapkan!"
echo " Silakan uji SSH dengan user deploy:"
echo "   ssh deploy@194.62.248.20"
echo "=========================================================="
