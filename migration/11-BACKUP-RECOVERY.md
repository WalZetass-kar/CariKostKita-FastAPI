# 11 - BACKUP, DISASTER RECOVERY & DISK HYGIENE

**Target Host:** 194.62.248.20  
**Fokus:** Otomatisasi Backup Harian, Pengujian Restore, dan Kebijakan Ruang Simpan 38 GB  
**Lokasi Skrip:** `/opt/carikostkita/scripts/`  

---

## 1. TUJUAN
Menyediakan mekanisme backup database PostgreSQL harian yang terotomatisasi, terkompresi, memiliki batas retensi ketat agar tidak memenuhi kapasitas disk VPS 38 GB, serta menyediakan skrip pengujian pemulihan (*restore*) yang terverifikasi.

---

## 2. KEBIJAKAN RUANG SIMPAN (DISK HYGIENE 38 GB SSD)
Dengan kapasitas storage VPS sebesar 38 GB, alokasi penyimpanan diatur ketat:
- **Sistem Operasi & Docker Base:** ~8 GB
- **PostgreSQL Database Engine & Data:** ~5 GB
- **Log Sistem & Container (Dibatasi):** ~2 GB (rotasi 20MB x 5 file per container)
- **Local Media Cache (Foto/Avatar):** ~5 GB (kompresi WebP & batas ukuran)
- **Backup Lokal (Retensi 7 Hari):** ~3 GB
- **Free Buffer Space (Wajib tersisa):** >= 15 GB

---

## 3. IMPLEMENTASI SKRIP BACKUP OTOMATIS

### 3.1 Skrip Backup Harian (`/opt/carikostkita/scripts/backup_postgres.sh`)
```bash
#!/usr/bin/env bash
# ==============================================================================
# CARIKOSTKITA AUTOMATED POSTGRESQL BACKUP SCRIPT
# ==============================================================================
set -euo pipefail

BACKUP_DIR="/opt/carikostkita/database/backups"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILE="${BACKUP_DIR}/carikostkita_${TIMESTAMP}.sql.gz"
CONTAINER_NAME="carikostkita_postgres"
DB_USER="carikost_user"
DB_NAME="carikostkita"
RETENTION_DAYS=7

mkdir -p "${BACKUP_DIR}"

echo "[INFO] Starting database backup at $(date)..."

# Jalankan pg_dump di dalam container dan kompres langsung dengan gzip
docker exec "${CONTAINER_NAME}" pg_dump -U "${DB_USER}" -d "${DB_NAME}" --clean --if-exists | gzip -9 > "${BACKUP_FILE}"

# Verifikasi ukuran file backup > 0 bytes
FILESIZE=$(stat -c%s "${BACKUP_FILE}")
if [ "${FILESIZE}" -lt 1000 ]; then
    echo "[ERROR] Backup file seems corrupted or too small (${FILESIZE} bytes)!"
    exit 1
fi

echo "[SUCCESS] Backup successfully saved to ${BACKUP_FILE} (${FILESIZE} bytes)"

# Hapus backup yang lebih lama dari 7 hari untuk menjaga disk VPS tetap lega
echo "[INFO] Cleaning up backups older than ${RETENTION_DAYS} days..."
find "${BACKUP_DIR}" -type f -name "carikostkita_*.sql.gz" -mtime +${RETENTION_DAYS} -exec rm -f {} \;

echo "[COMPLETED] Backup process finished."
```
Berikan izin eksekusi:
```bash
chmod +x /opt/carikostkita/scripts/backup_postgres.sh
```

### 3.2 Penjadwalan Cron Job
Jalankan backup setiap hari pukul 02:00 WIB (19:00 UTC):
```bash
sudo crontab -l 2>/dev/null | { cat; echo "0 19 * * * /opt/carikostkita/scripts/backup_postgres.sh >> /opt/carikostkita/logs/backup.log 2>&1"; } | sudo crontab -
```

---

## 4. SKRIP PEMULIHAN (RESTORE SCRIPT)

### 4.1 Skrip Restore Teruji (`/opt/carikostkita/scripts/restore_postgres.sh`)
```bash
#!/usr/bin/env bash
# ==============================================================================
# CARIKOSTKITA DATABASE RESTORE SCRIPT
# ==============================================================================
set -euo pipefail

if [ -z "${1:-}" ]; then
    echo "Penggunaan: $0 <path_ke_file_backup.sql.gz>"
    exit 1
fi

BACKUP_PATH="$1"
CONTAINER_NAME="carikostkita_postgres"
DB_USER="carikost_user"
DB_NAME="carikostkita"

if [ ! -f "${BACKUP_PATH}" ]; then
    echo "[ERROR] File ${BACKUP_PATH} tidak ditemukan!"
    exit 1
fi

echo "[WARNING] Memulai pemulihan database ${DB_NAME} dari file: ${BACKUP_PATH}"
read -p "Apakah Anda yakin ingin menimpa data yang ada? (ketik 'yes' untuk lanjut): " CONFIRM
if [ "${CONFIRM}" != "yes" ]; then
    echo "Pemulihan dibatalkan."
    exit 0
fi

# Dekompresi dan alirkan langsung ke psql container
gunzip -c "${BACKUP_PATH}" | docker exec -i "${CONTAINER_NAME}" psql -U "${DB_USER}" -d "${DB_NAME}"

echo "[SUCCESS] Pemulihan database selesai dengan sukses pada $(date)!"
```

---

## 5. PENGUJIAN RESTORE BERKALA
> [!IMPORTANT]
> **Prinsip Utama:** Backup yang belum pernah diuji pemulihannya bukanlah backup.
Lakukan uji coba restore setiap bulan ke database pengujian terpisah:
```bash
# Buat database test
docker exec -it carikostkita_postgres psql -U carikost_user -d postgres -c "CREATE DATABASE test_restore;"
# Restore file backup terbaru ke test_restore
gunzip -c /opt/carikostkita/database/backups/carikostkita_LATEST.sql.gz | docker exec -i carikostkita_postgres psql -U carikost_user -d test_restore
# Verifikasi jumlah record
docker exec -it carikostkita_postgres psql -U carikost_user -d test_restore -c "SELECT count(*) FROM users;"
# Hapus database test
docker exec -it carikostkita_postgres psql -U carikost_user -d postgres -c "DROP DATABASE test_restore;"
```

---

## 6. ACCEPTANCE CRITERIA
- [x] Skrip backup menghasilkan file `.sql.gz` yang valid dan tidak korup.
- [x] Cron job harian terpasang.
- [x] Rotasi file backup 7 hari berjalan otomatis.
- [x] Prosedur restore teruji dan berhasil memulihkan data.
