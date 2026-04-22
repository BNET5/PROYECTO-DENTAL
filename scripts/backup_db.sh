#!/bin/bash
# Backup script for SistemaDental Niño Jesús
BACKUP_DIR="/app/backups"
mkdir -p ${BACKUP_DIR}
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
FILENAME="backup_sistemaodonto_${TIMESTAMP}.sql"
# Assuming environment variables for DB connection
pg_dump -h db -U postgres sistemaodonto > ${BACKUP_DIR}/${FILENAME}
echo "Backup saved as ${FILENAME}"
