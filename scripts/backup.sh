#!/usr/bin/env bash
# ==============================================================================
# Botify n8n Enterprise Backup & Git Synchronization Script
# Author: Ingvar Kraemer (googyaipro)
# Role: Lead Automation Engineer / Senior AI Systems Architect
# ==============================================================================

set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(dirname "${SCRIPT_DIR}")"
BACKUP_DIR="${BASE_DIR}/backups"
WORKFLOWS_DIR="${BASE_DIR}/workflows"
DATE="$(date +"%Y-%m-%d_%H-%M-%S")"
TIMESTAMP="$(date +"%d.%m.%Y %H:%M:%S")"
CONTAINER_NAME="n8n"
RETENTION_DAYS=7

# Load environment variables if available
if [ -f "${BASE_DIR}/.env" ]; then
    # shellcheck disable=SC1091
    source "${BASE_DIR}/.env"
fi

mkdir -p "${BACKUP_DIR}" "${WORKFLOWS_DIR}"

echo "=========================================================="
echo "🚀 [${TIMESTAMP}] Starting Botify n8n Backup Routine"
echo "=========================================================="

START_TIME=$(date +%s)

# ------------------------------------------------------------------------------
# 1. Verify Docker container is running
# ------------------------------------------------------------------------------
if ! docker ps --format '{{.Names}}' | grep -Eq "^${CONTAINER_NAME}$"; then
    echo "❌ Error: Docker container '${CONTAINER_NAME}' is not running!"
    exit 1
fi

# ------------------------------------------------------------------------------
# 2. Hot atomic SQLite database snapshot (Zero-Downtime via VACUUM INTO)
# ------------------------------------------------------------------------------
echo "📦 1/5 Creating atomic SQLite database snapshot (VACUUM INTO)..."
DB_TEMP_PATH="/tmp/n8n_backup_${DATE}.sqlite"
DB_HOST_DEST="${BACKUP_DIR}/database_${DATE}.sqlite"

docker exec "${CONTAINER_NAME}" node -e '
const sqlite3 = require("/usr/local/lib/node_modules/n8n/node_modules/sqlite3");
const db = new sqlite3.Database("/home/node/.n8n/database.sqlite");
db.run("VACUUM INTO \"'"${DB_TEMP_PATH}"'\"", (err) => {
  if (err) {
    console.error("Vacuum failed:", err);
    process.exit(1);
  }
  process.exit(0);
});
'

docker cp "${CONTAINER_NAME}:${DB_TEMP_PATH}" "${DB_HOST_DEST}"
docker exec "${CONTAINER_NAME}" rm -f "${DB_TEMP_PATH}"

DB_SIZE_HUMAN=$(du -h "${DB_HOST_DEST}" | cut -f1)
echo "✅ SQLite snapshot created: ${DB_HOST_DEST} (${DB_SIZE_HUMAN})"

# ------------------------------------------------------------------------------
# 3. Export all workflows to clean, individually tracked JSON files
# ------------------------------------------------------------------------------
echo "📄 2/5 Exporting workflows from n8n instance..."
EXPORT_TEMP="/tmp/workflows_export_${DATE}.json"
docker exec "${CONTAINER_NAME}" n8n export:workflow --all --output="${EXPORT_TEMP}"
docker cp "${CONTAINER_NAME}:${EXPORT_TEMP}" "${BACKUP_DIR}/workflows_all_${DATE}.json"
docker exec "${CONTAINER_NAME}" rm -f "${EXPORT_TEMP}"

# Split into individual formatted JSON files in workflows/ directory
python3 - << EOF
import json, os, re

dump_path = "${BACKUP_DIR}/workflows_all_${DATE}.json"
out_dir = "${WORKFLOWS_DIR}"
with open(dump_path, 'r', encoding='utf-8') as f:
    workflows = json.load(f)

count = 0
for wf in workflows:
    name = wf.get('name', 'unnamed')
    # Only export official Botify workflows into version control
    if not (name.startswith('0') and 'Botify' in name):
        continue
    # Sanitize file name
    safe_name = re.sub(r'[^a-zA-Z0-9_\-]', '_', name).strip('_')
    wf_id = wf.get('id', 'noid')
    filename = f"{safe_name}.json"
    filepath = os.path.join(out_dir, filename)
    with open(filepath, 'w', encoding='utf-8') as out_f:
        json.dump([wf], out_f, ensure_ascii=False, indent=2)
    count += 1

print(f"✅ Formatted and saved {count} individual workflows into {out_dir}")
EOF

rm -f "${BACKUP_DIR}/workflows_all_${DATE}.json"

# ------------------------------------------------------------------------------
# 4. Create compressed tarball archive
# ------------------------------------------------------------------------------
echo "🗜 3/5 Creating compressed backup archive..."
ARCHIVE_PATH="${BACKUP_DIR}/n8n_backup_${DATE}.tar.gz"

tar -czf "${ARCHIVE_PATH}" \
    -C "${BACKUP_DIR}" "database_${DATE}.sqlite" \
    -C "${BASE_DIR}" "workflows" \
    -C "${BASE_DIR}" "docker-compose.yml" 2>/dev/null || \
tar -czf "${ARCHIVE_PATH}" \
    -C "${BACKUP_DIR}" "database_${DATE}.sqlite" \
    -C "${BASE_DIR}" "workflows"

rm -f "${DB_HOST_DEST}"
ARCHIVE_SIZE=$(du -h "${ARCHIVE_PATH}" | cut -f1)
echo "✅ Compressed archive created: ${ARCHIVE_PATH} (${ARCHIVE_SIZE})"

# ------------------------------------------------------------------------------
# 5. Rotation: Remove local backups older than ${RETENTION_DAYS} days
# ------------------------------------------------------------------------------
echo "🧹 4/5 Rotating old backup archives (Retention: ${RETENTION_DAYS} days)..."
DELETED_COUNT=$(find "${BACKUP_DIR}" -type f -name "n8n_backup_*.tar.gz" -mtime +"${RETENTION_DAYS}" -print -delete | wc -l)
echo "✅ Deleted ${DELETED_COUNT} old backup archive(s)."

# ------------------------------------------------------------------------------
# 6. Git Version Control: Auto-commit & push changes
# ------------------------------------------------------------------------------
echo "🐙 5/5 Synchronizing with Git repository..."
GIT_STATUS_MSG="No Git repository found"
GIT_HASH=""

if [ -d "${BASE_DIR}/.git" ]; then
    cd "${BASE_DIR}"
    for item in workflows/ scripts/ docker-compose.yml .gitignore .env.example *.md *.csv; do
        if [ -e "${item}" ]; then
            git add "${item}" 2>/dev/null || true
        fi
    done
    
    if ! git diff --cached --quiet; then
        git commit -m "Auto-backup: ${TIMESTAMP} [workflow & config sync]"
        GIT_HASH=$(git rev-parse --short HEAD)
        GIT_STATUS_MSG="Committed (${GIT_HASH})"
        
        # Check if remote repository is configured
        if git remote | grep -q "origin"; then
            echo "Pushing changes to Git remote (origin)..."
            if git push origin "$(git rev-parse --abbrev-ref HEAD)" 2>/dev/null; then
                GIT_STATUS_MSG="Pushed to origin (${GIT_HASH})"
                echo "✅ Successfully pushed to remote repository."
            else
                GIT_STATUS_MSG="Committed (${GIT_HASH}), push failed (check SSH keys)"
                echo "⚠️ Warning: Git push failed. Verify SSH keys or network access."
            fi
        fi
    else
        GIT_STATUS_MSG="Clean (No workflow changes)"
        echo "ℹ️ Workflows are unchanged in Git."
    fi
else
    echo "ℹ️ Git is not initialized in ${BASE_DIR}. Run 'git init' to enable versioning."
fi

END_TIME=$(date +%s)
DURATION=$((END_TIME - START_TIME))

echo "=========================================================="
echo "🎉 Backup successfully finished in ${DURATION}s!"
echo "   Archive: ${ARCHIVE_PATH} (${ARCHIVE_SIZE})"
echo "   Git:     ${GIT_STATUS_MSG}"
echo "=========================================================="

# ------------------------------------------------------------------------------
# 7. Optional Telegram Alert (if credentials are set in .env)
# ------------------------------------------------------------------------------
if [ -n "${TELEGRAM_BOT_TOKEN}" ] && [ -n "${TELEGRAM_ADMIN_CHAT_ID}" ]; then
    TG_TEXT="💾 <b>N8N AUTOMATED BACKUP REPORT</b>%0A"
    TG_TEXT="${TG_TEXT}━━━━━━━━━━━━━━━━━━━━%0A"
    TG_TEXT="${TG_TEXT}✅ <b>Status:</b> Successfully completed%0A"
    TG_TEXT="${TG_TEXT}📦 <b>Archive Size:</b> <code>${ARCHIVE_SIZE}</code>%0A"
    TG_TEXT="${TG_TEXT}🐙 <b>Git Status:</b> <code>${GIT_STATUS_MSG}</code>%0A"
    TG_TEXT="${TG_TEXT}⏱ <b>Duration:</b> <code>${DURATION}s</code>%0A"
    TG_TEXT="${TG_TEXT}🕒 <b>Timestamp:</b> <code>${TIMESTAMP}</code>%0A"
    TG_TEXT="${TG_TEXT}━━━━━━━━━━━━━━━━━━━━"

    curl -s -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
        -d "chat_id=${TELEGRAM_ADMIN_CHAT_ID}" \
        -d "text=${TG_TEXT}" \
        -d "parse_mode=HTML" > /dev/null 2>&1 || true
fi

exit 0
