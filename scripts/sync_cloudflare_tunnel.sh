#!/usr/bin/env bash
# ==============================================================================
# Botify Cloudflare Tunnel Auto-Sync Utility
# Author: Ingvar Kraemer (googyaipro)
# Role: Lead Automation Engineer / Senior AI Systems Architect
# ==============================================================================

set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(dirname "${SCRIPT_DIR}")"
ENV_FILE="${BASE_DIR}/.env"

if [ -f "${ENV_FILE}" ]; then
    set -a
    # shellcheck disable=SC1090
    source "${ENV_FILE}"
    set +a
fi

BOT_TOKEN="${TELEGRAM_BOT_TOKEN:-}"
ADMIN_GROUP_ID="${TELEGRAM_ADMIN_GROUP_ID:-}"
N8N_WEBHOOK_PATH="${N8N_WEBHOOK_PATH:-webhook/d4077310-7daa-4b4d-9106-24cb71ea7cad/webhook}"
N8N_SECRET_TOKEN="${N8N_SECRET_TOKEN:-}"

if [ -z "${BOT_TOKEN}" ] || [ -z "${ADMIN_GROUP_ID}" ]; then
    echo "❌ Ошибка: Задайте TELEGRAM_BOT_TOKEN и TELEGRAM_ADMIN_GROUP_ID в ${ENV_FILE}"
    exit 1
fi

echo "=========================================================="
echo "⚡️ Botify Cloudflare Tunnel & Telegram Webhook Auto-Sync"
echo "=========================================================="

NEW_URL="$1"

# 1. If not provided via argument, ask user or try to detect
if [ -z "${NEW_URL}" ]; then
    echo "🔍 Checking running cloudflared process..."
    # Attempt to read current tunnel url from journal or process if available
    DETECTED_URL=$(journalctl -u cloudflared -n 50 --no-pager 2>/dev/null | grep -oE 'https://[a-zA-Z0-9.-]+\.trycloudflare\.com' | tail -n 1 || true)
    
    if [ -n "${DETECTED_URL}" ]; then
        echo "✅ Detected active tunnel URL: ${DETECTED_URL}"
        NEW_URL="${DETECTED_URL}"
    else
        read -r -p "👉 Вставьте новый Cloudflare URL (например, https://abc-def.trycloudflare.com): " NEW_URL
    fi
fi

# Clean trailing slashes
NEW_URL=$(echo "${NEW_URL}" | sed -e 's|/*$||')

if [[ ! "${NEW_URL}" =~ ^https:// ]]; then
    echo "❌ Ошибка: URL должен начинаться с https://"
    exit 1
fi

DOMAIN=$(echo "${NEW_URL}" | sed -e 's|^https://||')
FULL_WEBHOOK_URL="${NEW_URL}/${N8N_WEBHOOK_PATH}"

echo "🌐 Domain:      ${DOMAIN}"
echo "🔗 Webhook URL: ${FULL_WEBHOOK_URL}"

# 2. Update .env
if [ -f "${ENV_FILE}" ]; then
    echo "📝 Обновление ${ENV_FILE}..."
    sed -i -E "s|^DOMAIN_NAME=.*|DOMAIN_NAME=${DOMAIN}|" "${ENV_FILE}"
    sed -i -E "s|^WEBHOOK_URL=.*|WEBHOOK_URL=${NEW_URL}/|" "${ENV_FILE}"
    sed -i -E "s|^N8N_WEBHOOK_URL=.*|N8N_WEBHOOK_URL=${NEW_URL}/|" "${ENV_FILE}"
    echo "✅ .env обновлён."
fi

# 3. Update Telegram Webhook
echo "🤖 Регистрация Webhook в Telegram Bot API..."
TG_RESP=$(curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/setWebhook" \
    -H "Content-Type: application/json" \
    -d "{\"url\":\"${FULL_WEBHOOK_URL}\",\"allowed_updates\":[\"message\",\"callback_query\"],\"secret_token\":\"${N8N_SECRET_TOKEN}\"}")

OK=$(echo "${TG_RESP}" | jq -r '.ok // false')
DESC=$(echo "${TG_RESP}" | jq -r '.description // "Unknown"')

if [ "${OK}" == "true" ]; then
    echo "✅ Telegram Webhook успешно обновлён! (${DESC})"
else
    echo "❌ Ошибка Telegram Webhook: ${DESC}"
    echo "Ответ API: ${TG_RESP}"
    exit 1
fi

# 4. Notify Manager Console in Telegram
echo "📢 Отправка уведомления в группу менеджеров..."
ALERT_MSG="⚡️ <b>Cloudflare Tunnel переключен!</b>%0A%0A🌐 <b>Новый адрес:</b> <code>${NEW_URL}</code>%0A🤖 <b>Telegram Webhook:</b> Активен%0A💼 <b>CRM:</b> FreeCRM.com подключена"

curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
    -d "chat_id=${ADMIN_GROUP_ID}&text=${ALERT_MSG}&parse_mode=HTML" >/dev/null || true

echo "=========================================================="
echo "🎉 Готово! Бот и вебхуки полностью синхронизированы."
echo "=========================================================="
