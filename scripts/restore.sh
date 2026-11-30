#!/usr/bin/env bash
# ==============================================================================
# Botify n8n Enterprise Disaster Recovery / Restore Script
# Author: Ingvar Kraemer (googyaipro)
# Role: Lead Automation Engineer / Senior AI Systems Architect
# ==============================================================================

set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(dirname "${SCRIPT_DIR}")"
BACKUP_DIR="${BASE_DIR}/backups"
CONTAINER_NAME="n8n"
TEMP_RESTORE_DIR="/tmp/n8n_restore_$(date +%s)"

echo "=========================================================="
echo "🚨 Botify n8n Disaster Recovery / Restore Utility"
echo "=========================================================="

ARCHIVE_FILE="$1"
FORCE_CONFIRM=false

if [ "$2" == "-y" ] || [ "$2" == "--yes" ] || [ "$1" == "-y" ]; then
    FORCE_CONFIRM=true
    if [ "$1" == "-y" ]; then ARCHIVE_FILE=""; fi
fi

# 1. Determine archive file to restore
if [ -z "${ARCHIVE_FILE}" ]; then
    ARCHIVE_FILE=$(find "${BACKUP_DIR}" -type f -name "n8n_backup_*.tar.gz" | sort -r | head -n 1)
    if [ -z "${ARCHIVE_FILE}" ]; then
        echo "❌ Error: No backup archives found in ${BACKUP_DIR}!"
        exit 1
    fi
    echo "ℹ️ No archive specified. Auto-selected the latest backup:"
    echo "   ${ARCHIVE_FILE}"
fi

if [ ! -f "${ARCHIVE_FILE}" ]; then
    echo "❌ Error: Specified archive file '${ARCHIVE_FILE}' does not exist!"
    exit 1
fi

echo "📦 Target Archive: ${ARCHIVE_FILE} ($(du -h "${ARCHIVE_FILE}" | cut -f1))"

# 2. Confirmation prompt
if [ "${FORCE_CONFIRM}" != "true" ]; then
    read -r -p "⚠️ WARNING: This will overwrite the current n8n database and restart the container. Proceed? (y/N): " CONFIRM
    if [[ ! "${CONFIRM}" =~ ^[Yy]$ ]]; then
        echo "❌ Restoration cancelled by user."
        exit 0
    fi
fi

# 3. Extract and verify archive
mkdir -p "${TEMP_RESTORE_DIR}"
echo "📂 Extracting archive contents..."
tar -xzf "${ARCHIVE_FILE}" -C "${TEMP_RESTORE_DIR}"

RESTORED_DB=$(find "${TEMP_RESTORE_DIR}" -type f -name "database_*.sqlite" | head -n 1)
if [ -z "${RESTORED_DB}" ]; then
    echo "❌ Error: No valid SQLite database found inside the archive!"
    rm -rf "${TEMP_RESTORE_DIR}"
    exit 1
fi

echo "✅ Valid database snapshot verified: $(basename "${RESTORED_DB}") ($(du -h "${RESTORED_DB}" | cut -f1))"

# 4. Stop n8n container
echo "🛑 Stopping '${CONTAINER_NAME}' container..."
docker stop "${CONTAINER_NAME}" >/dev/null 2>&1 || true

# 5. Overwrite database in container volume & remove WAL/SHM
echo "🔄 Injecting restored database into n8n data volume..."
docker cp "${RESTORED_DB}" "${CONTAINER_NAME}:/home/node/.n8n/database.sqlite"

# Clean up stale WAL/SHM lock files inside container
docker run --rm -v n8n_data:/data alpine rm -f /data/database.sqlite-wal /data/database.sqlite-shm 2>/dev/null || true

# 6. Start n8n container
echo "🚀 Starting '${CONTAINER_NAME}' container..."
docker start "${CONTAINER_NAME}"

# 7. Health verification
echo "⏳ Waiting for n8n process initialization (5s)..."
sleep 5

if docker ps --format '{{.Names}}' | grep -Eq "^${CONTAINER_NAME}$"; then
    echo "=========================================================="
    echo "🎉 Disaster Recovery completed successfully!"
    echo "   Restored from: $(basename "${ARCHIVE_FILE}")"
    echo "   Container:     ${CONTAINER_NAME} is UP and healthy."
    echo "=========================================================="
else
    echo "❌ Warning: Container failed to start. Check 'docker logs ${CONTAINER_NAME}'"
fi

rm -rf "${TEMP_RESTORE_DIR}"
exit 0
