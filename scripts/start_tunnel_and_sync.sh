#!/usr/bin/env bash
# ==============================================================================
# Botify One-Click Tunnel Launcher & Auto-Sync
# Starts cloudflared, extracts temporary URL, and syncs Telegram Webhook in 1 click
# ==============================================================================

set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_FILE="/tmp/cloudflared_botify.log"

echo "=========================================================="
echo "🚀 Запуск Cloudflare Tunnel и авто-синхронизация"
echo "=========================================================="

# Stop existing quick cloudflared tunnels if needed
pkill -f "cloudflared tunnel --url" 2>/dev/null || true
sleep 1

echo "🌐 Запуск cloudflared в фоне..."
nohup cloudflared tunnel --url http://localhost:5678 > "${LOG_FILE}" 2>&1 &
TUNNEL_PID=$!

echo "⏳ Ожидание выделения публичного URL от Cloudflare (PID: ${TUNNEL_PID})..."

FOUND_URL=""
for i in {1..30}; do
    if [ -f "${LOG_FILE}" ]; then
        FOUND_URL=$(grep -oE 'https://[a-zA-Z0-9.-]+\.trycloudflare\.com' "${LOG_FILE}" | head -n 1 || true)
        if [ -n "${FOUND_URL}" ]; then
            break
        fi
    fi
    sleep 1
done

if [ -z "${FOUND_URL}" ]; then
    echo "❌ Ошибка: Не удалось получить URL из ${LOG_FILE} за 30 секунд."
    exit 1
fi

echo "✅ Выделен публичный адрес: ${FOUND_URL}"

# Execute sync script
"${SCRIPT_DIR}/sync_cloudflare_tunnel.sh" "${FOUND_URL}"

echo ""
echo "💡 Чтобы остановить туннель: pkill -f 'cloudflared tunnel --url'"
