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
DB_USER="${POSTGRES_USER:-carikost_user}"
DB_NAME="${POSTGRES_DB:-carikostkita}"

if [ ! -f "${BACKUP_PATH}" ]; then
    echo "[ERROR] File ${BACKUP_PATH} tidak ditemukan!"
    exit 1
fi

echo "[WARNING] Memulai pemulihan database ${DB_NAME} dari file: ${BACKUP_PATH}"
echo "Tindakan ini akan menimpa data yang ada saat ini."
read -p "Ketik 'yes' untuk melanjutkan proses restore: " CONFIRM
if [ "${CONFIRM}" != "yes" ]; then
    echo "Pemulihan dibatalkan."
    exit 0
fi

# Decompress and stream directly into psql container
gunzip -c "${BACKUP_PATH}" | docker exec -i "${CONTAINER_NAME}" psql -U "${DB_USER}" -d "${DB_NAME}"

echo "[SUCCESS] Pemulihan database selesai dengan sukses pada $(date)!"
