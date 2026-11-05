#!/usr/bin/env bash
# ==============================================================================
# CARIKOSTKITA AUTOMATED POSTGRESQL BACKUP SCRIPT
# ==============================================================================
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/opt/carikostkita/database/backups}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILE="${BACKUP_DIR}/carikostkita_${TIMESTAMP}.sql.gz"
CONTAINER_NAME="carikostkita_postgres"
DB_USER="${POSTGRES_USER:-carikost_user}"
DB_NAME="${POSTGRES_DB:-carikostkita}"
RETENTION_DAYS=7

mkdir -p "${BACKUP_DIR}"

echo "[INFO] Starting database backup at $(date)..."

# Dump database through docker container directly into compressed gzip
docker exec "${CONTAINER_NAME}" pg_dump -U "${DB_USER}" -d "${DB_NAME}" --clean --if-exists | gzip -9 > "${BACKUP_FILE}"

# Verify file exists and has content
FILESIZE=$(stat -c%s "${BACKUP_FILE}")
if [ "${FILESIZE}" -lt 500 ]; then
    echo "[ERROR] Backup file seems corrupted or too small (${FILESIZE} bytes)!"
    exit 1
fi

echo "[SUCCESS] Backup successfully saved to ${BACKUP_FILE} (${FILESIZE} bytes)"

# Delete backups older than retention days to protect 38GB disk space
echo "[INFO] Cleaning up backups older than ${RETENTION_DAYS} days..."
find "${BACKUP_DIR}" -type f -name "carikostkita_*.sql.gz" -mtime +${RETENTION_DAYS} -exec rm -f {} \;

echo "[COMPLETED] Backup process finished."
