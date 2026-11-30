#!/usr/bin/env python3
"""
Convert all remaining Bitrix24 nodes across Workflows 01, 03, 04, 05 to FreeCRM.com
Author: Ingvar Kraemer (googyaipro)
"""

import json, os, re

def remap_connections(connections, rename_map):
    new_conn = {}
    for src, branch_dict in connections.items():
        src_key = rename_map.get(src, src)
        new_branches = {}
        for branch_name, branch_outputs in branch_dict.items():
            new_outputs = []
            for output_group in branch_outputs:
                new_group = []
                for item in output_group:
                    target_name = rename_map.get(item['node'], item['node'])
                    new_group.append({**item, 'node': target_name})
                new_outputs.append(new_group)
            new_branches[branch_name] = new_outputs
        new_conn[src_key] = new_branches
    return new_conn


# ==============================================================================
# 1. Update Workflow 03 (03_Botify_Telegram_Broadcast_Engine)
# ==============================================================================
path_03 = 'workflows/03_Botify_Telegram_Broadcast_Engine.json'
with open(path_03, 'r', encoding='utf-8') as f:
    wf_03 = json.load(f)[0]

wf_03['name'] = '03_Botify_Telegram_Broadcast_Engine'
wf_03['description'] = 'Широковещательная рассылка аудитории FreeCRM с персонализацией и аналитикой'

rename_map_03 = {'Fetch Leads from Bitrix24': 'Fetch Leads from FreeCRM'}

for n in wf_03['nodes']:
    if n['name'] == 'Init Broadcast Parameters':
        n['parameters']['jsCode'] = """// Initialize broadcast parameters
const input = $input.first()?.json || {};
const defaultText = '🔥 Специальное предложение от Botify для {name}!\\n\\nЗапустите автономного Telegram-бота для вашего бизнеса со скидкой 20%.\\n\\n🚀 Бесшовная интеграция с FreeCRM под ключ.\\nНажмите ниже, чтобы закрепить скидку:';
const broadcastText = input.broadcastText || defaultText;
const adminChatId = String(input.adminChatId || $env.TELEGRAM_ADMIN_CHAT_ID || '');
const startTime = Date.now();

return [{
  json: {
    broadcastText,
    adminChatId,
    startTime
  }
}];"""
    elif n['name'] == 'Fetch Leads from Bitrix24':
        n['name'] = 'Fetch Leads from FreeCRM'
        n['parameters'] = {
            'method': 'GET',
            'url': "={{ ($env.FREECRM_API_URL || 'https://api.freecrm.com/api/1') + '/contacts/?limit=100' }}",
            'sendHeaders': True,
            'headerParameters': {
                'parameters': [
                    {'name': 'Authorization', 'value': "=Token {{ $env.FREECRM_TOKEN }}"},
                    {'name': 'Content-Type', 'value': 'application/json'}
                ]
            },
            'options': {}
        }
        n['retryOnFail'] = True
        n['maxTries'] = 3
        n['waitBetweenTries'] = 2000
    elif n['name'] == 'Format Audience & Personalize Messages':
        n['parameters']['jsCode'] = """function formatToHtml(raw) {
  if (!raw) return '';
  let s = String(raw);
  s = s.replace(/\\*\\*(.*?)\\*\\*/g, '<b>$1</b>');
  s = s.replace(/(^|[^*])\\*([^*]+)\\*([^*]|$)/g, '$1<b>$2</b>$3');
  s = s.replace(/(^|[^_])_([^_]+)_([^_]|$)/g, '$1<i>$2</i>$3');
  s = s.replace(/`([^`]+)`/g, '<code>$1</code>');
  return s;
}

const config = $('Init Broadcast Parameters').first().json;
const res = $json.response || $json;
const contacts = Array.isArray(res.results) ? res.results : (Array.isArray($json.result) ? $json.result : []);

if (!Array.isArray(contacts) || contacts.length === 0) {
  return [{
    json: {
      hasAudience: false,
      adminChatId: config.adminChatId,
      broadcastText: config.broadcastText,
      totalCount: 0,
      startTime: config.startTime
    }
  }];
}

const uniqueMap = new Map();
for (const c of contacts) {
  let rawTg = '';
  if (Array.isArray(c.tags)) {
    for (const t of c.tags) {
      const tName = (t.name || t || '').toString();
      if (tName.startsWith('tg_')) {
        rawTg = tName.replace('tg_', '').trim();
        break;
      }
    }
  }
  if (!rawTg && c.description) {
    const match = c.description.match(/(?:Chat ID|ID):\\s*(\\d+)/i);
    if (match) rawTg = match[1];
  }
  if (rawTg && !uniqueMap.has(rawTg)) {
    uniqueMap.set(rawTg, {
      ID: c.id,
      NAME: c.first_name || 'Клиент',
      chatId: rawTg
    });
  }
}

const uniqueLeads = Array.from(uniqueMap.values());
if (uniqueLeads.length === 0) {
  return [{
    json: {
      hasAudience: false,
      adminChatId: config.adminChatId,
      broadcastText: config.broadcastText,
      totalCount: 0,
      startTime: config.startTime
    }
  }];
}

const total = uniqueLeads.length;
return uniqueLeads.map((lead, idx) => {
  const leadName = (lead.NAME || '').trim() || 'Клиент';
  const textWithName = config.broadcastText.replace(/\\{name\\}/gi, leadName);
  const personalizedText = formatToHtml(textWithName);

  return {
    json: {
      hasAudience: true,
      leadId: lead.ID,
      name: leadName,
      chatId: lead.chatId,
      text: personalizedText,
      adminChatId: config.adminChatId,
      index: idx + 1,
      totalCount: total,
      startTime: config.startTime
    }
  };
});"""
    elif n['name'] == 'Send Empty Audience Notice to Admin':
        n['parameters']['text'] = "=⚠️ <b>Botify Broadcast Not Executed</b>\\n\\nNo leads with a valid Telegram Chat ID were found in FreeCRM."

wf_03['connections'] = remap_connections(wf_03['connections'], rename_map_03)

with open(path_03, 'w', encoding='utf-8') as f:
    json.dump([wf_03], f, ensure_ascii=False, indent=2)
print('✅ Updated Workflow 03 (03_Botify_Telegram_Broadcast_Engine.json)')


# ==============================================================================
# 2. Update Workflow 04 (04_Botify_Google_Sheets_Campaign_Engine)
# ==============================================================================
path_04 = 'workflows/04_Botify_Google_Sheets_Campaign_Engine.json'
with open(path_04, 'r', encoding='utf-8') as f:
    wf_04 = json.load(f)[0]

wf_04['name'] = '04_Botify_Google_Sheets_Campaign_Engine'
wf_04['description'] = 'Маркетинговые промо-кампании из Google Таблиц с аудиторией FreeCRM'

rename_map_04 = {'Fetch Leads from Bitrix24': 'Fetch Leads from FreeCRM'}

for n in wf_04['nodes']:
    if n['name'] == 'Fetch Leads from Bitrix24':
        n['name'] = 'Fetch Leads from FreeCRM'
        n['parameters'] = {
            'method': 'GET',
            'url': "={{ ($env.FREECRM_API_URL || 'https://api.freecrm.com/api/1') + '/contacts/?limit=100' }}",
            'sendHeaders': True,
            'headerParameters': {
                'parameters': [
                    {'name': 'Authorization', 'value': "=Token {{ $env.FREECRM_TOKEN }}"},
                    {'name': 'Content-Type', 'value': 'application/json'}
                ]
            },
            'options': {}
        }
        n['continueOnFail'] = True
    elif n['name'] == 'Personalize for Each Client':
        n['parameters']['jsCode'] = """let campaign;
try {
  campaign = $('Parse CSV & Filter by Date').first()?.json;
} catch(e) {}

if (!campaign || !campaign.campaignId) {
  return [];
}

let triggerData;
try {
  triggerData = $('Execute Workflow Trigger')?.first()?.json;
} catch(e) {}

const targetChatId = triggerData?.chatId;
const buttonText = campaign.buttonText || '🎁 Learn More';

const cleanTitle = (campaign.title || '').replace(/[*_`]/g, '').trim();
const boldTitle = cleanTitle ? `<b>${cleanTitle}</b>\\n\\n` : '';

if (targetChatId) {
  const clientName = triggerData.userName || 'Клиент';
  const rawText = campaign.messageText || '🔥 Специальное предложение от Botify для {name}!';
  const formattedBody = rawText
    .replace(/{name}/gi, clientName)
    .replace(/{client_name}/gi, clientName);
  const messageText = `${boldTitle}${formattedBody}`;

  return [{
    json: {
      leadId: triggerData.userId || '1',
      clientName: clientName,
      chatId: targetChatId,
      campaignId: campaign.campaignId,
      campaignTitle: campaign.title,
      buttonText: buttonText,
      messageText: messageText,
      noActiveCampaign: !!campaign.noActiveCampaign
    }
  }];
}

const res = $json.response || $json;
const contacts = Array.isArray(res.results) ? res.results : (Array.isArray($json.result) ? $json.result : []);
if (!Array.isArray(contacts) || contacts.length === 0) {
  return [];
}

const uniqueMap = new Map();
for (const c of contacts) {
  let rawTg = '';
  if (Array.isArray(c.tags)) {
    for (const t of c.tags) {
      const tName = (t.name || t || '').toString();
      if (tName.startsWith('tg_')) {
        rawTg = tName.replace('tg_', '').trim();
        break;
      }
    }
  }
  if (!rawTg && c.description) {
    const match = c.description.match(/(?:Chat ID|ID):\\s*(\\d+)/i);
    if (match) rawTg = match[1];
  }
  if (rawTg && !uniqueMap.has(rawTg)) {
    uniqueMap.set(rawTg, {
      ID: c.id,
      NAME: c.first_name || 'Клиент',
      chatId: rawTg
    });
  }
}

return Array.from(uniqueMap.values()).map(item => {
  const clientName = item.NAME || 'Клиент';
  const rawText = campaign.messageText || '🔥 Специальное предложение для {name}!';
  const formattedBody = rawText
    .replace(/{name}/gi, clientName)
    .replace(/{client_name}/gi, clientName);
  const messageText = `${boldTitle}${formattedBody}`;

  return {
    json: {
      leadId: item.ID,
      clientName: clientName,
      chatId: item.chatId,
      campaignId: campaign.campaignId,
      campaignTitle: campaign.title,
      buttonText: buttonText,
      messageText: messageText,
      noActiveCampaign: false
    }
  };
});"""

wf_04['connections'] = remap_connections(wf_04['connections'], rename_map_04)

with open(path_04, 'w', encoding='utf-8') as f:
    json.dump([wf_04], f, ensure_ascii=False, indent=2)
print('✅ Updated Workflow 04 (04_Botify_Google_Sheets_Campaign_Engine.json)')


# ==============================================================================
# 3. Update Workflow 05 (05_Botify_News_Broadcast_Engine)
# ==============================================================================
path_05 = 'workflows/05_Botify_News_Broadcast_Engine.json'
with open(path_05, 'r', encoding='utf-8') as f:
    wf_05 = json.load(f)[0]

wf_05['name'] = '05_Botify_News_Broadcast_Engine'
wf_05['description'] = 'Трансляция новостей и IT-дайджестов из Google Таблиц клиентам FreeCRM'

rename_map_05 = {'Fetch Leads from Bitrix24': 'Fetch Leads from FreeCRM'}

for n in wf_05['nodes']:
    if n['name'] == 'Fetch Leads from Bitrix24':
        n['name'] = 'Fetch Leads from FreeCRM'
        n['parameters'] = {
            'method': 'GET',
            'url': "={{ ($env.FREECRM_API_URL || 'https://api.freecrm.com/api/1') + '/contacts/?limit=100' }}",
            'sendHeaders': True,
            'headerParameters': {
                'parameters': [
                    {'name': 'Authorization', 'value': "=Token {{ $env.FREECRM_TOKEN }}"},
                    {'name': 'Content-Type', 'value': 'application/json'}
                ]
            },
            'options': {}
        }
        n['continueOnFail'] = True
    elif n['name'] == 'Personalize News for Each Client':
        n['parameters']['jsCode'] = """let newsItem;
try {
  newsItem = $('Parse News CSV & Filter by Date').first()?.json;
} catch(e) {}

if (!newsItem || !newsItem.id_news) {
  return [];
}

let triggerData;
try {
  triggerData = $('Execute Workflow Trigger')?.first()?.json;
} catch(e) {}

const targetChatId = triggerData?.chatId;
const newsUrl = newsItem.newsUrl || `https://botify.studio/news/${newsItem.id_news}`;
const rawTitle = (newsItem.title || '').trim();

const cleanTitle = rawTitle.replace(/[*_`]/g, '').trim();
const boldTitle = cleanTitle ? `<b>${cleanTitle}</b>\\n\\n` : '';

if (targetChatId) {
  const clientName = triggerData.userName || 'Клиент';
  const rawText = newsItem.messageText || '📢 Новости технологий для {name}!';
  const formattedBody = rawText
    .replace(/{name}/gi, clientName)
    .replace(/{client_name}/gi, clientName);
  const messageText = `${boldTitle}${formattedBody}`;

  return [{
    json: {
      leadId: triggerData.userId || '1',
      clientName: clientName,
      chatId: targetChatId,
      id_news: newsItem.id_news,
      newsTitle: rawTitle,
      newsUrl: newsUrl,
      messageText: messageText
    }
  }];
}

const res = $json.response || $json;
const contacts = Array.isArray(res.results) ? res.results : (Array.isArray($json.result) ? $json.result : []);
if (!Array.isArray(contacts) || contacts.length === 0) {
  return [];
}

const uniqueMap = new Map();
for (const c of contacts) {
  let rawTg = '';
  if (Array.isArray(c.tags)) {
    for (const t of c.tags) {
      const tName = (t.name || t || '').toString();
      if (tName.startsWith('tg_')) {
        rawTg = tName.replace('tg_', '').trim();
        break;
      }
    }
  }
  if (!rawTg && c.description) {
    const match = c.description.match(/(?:Chat ID|ID):\\s*(\\d+)/i);
    if (match) rawTg = match[1];
  }
  if (rawTg && !uniqueMap.has(rawTg)) {
    uniqueMap.set(rawTg, {
      ID: c.id,
      NAME: c.first_name || 'Клиент',
      chatId: rawTg
    });
  }
}

return Array.from(uniqueMap.values()).map(item => {
  const clientName = item.NAME || 'Клиент';
  const rawText = newsItem.messageText || '📢 Новости для {name}!';
  const formattedBody = rawText
    .replace(/{name}/gi, clientName)
    .replace(/{client_name}/gi, clientName);
  const messageText = `${boldTitle}${formattedBody}`;

  return {
    json: {
      leadId: item.ID,
      clientName: clientName,
      chatId: item.chatId,
      id_news: newsItem.id_news,
      newsTitle: rawTitle,
      newsUrl: newsUrl,
      messageText: messageText
    }
  };
});"""

wf_05['connections'] = remap_connections(wf_05['connections'], rename_map_05)

with open(path_05, 'w', encoding='utf-8') as f:
    json.dump([wf_05], f, ensure_ascii=False, indent=2)
print('✅ Updated Workflow 05 (05_Botify_News_Broadcast_Engine.json)')


# ==============================================================================
# 4. Update Workflow 01 (01_Botify_Telegram_Main_Bot)
# ==============================================================================
path_01 = 'workflows/01_Botify_Telegram_Main_Bot.json'
with open(path_01, 'r', encoding='utf-8') as f:
    wf_01 = json.load(f)[0]

node_rename_map = {
    'Call Bitrix24 Sub-Workflow': 'Call FreeCRM Sub-Workflow',
    'Call Bitrix24 Sub-Workflow for AI Lead': 'Call FreeCRM Sub-Workflow for AI Lead',
    'Call Bitrix24 Sub-Workflow for Document': 'Call FreeCRM Sub-Workflow for Document',
    'Find Lead by Telegram ID': 'Find Lead in FreeCRM by Telegram ID',
    'Log Promo in Bitrix24 Timeline': 'Log Promo Confirmation',
    'Query Bitrix24 Broadcast Audience': 'Query FreeCRM Broadcast Audience'
}

for n in wf_01['nodes']:
    old_name = n['name']
    if old_name in node_rename_map:
        n['name'] = node_rename_map[old_name]
    
    # Update Find Lead node
    if n['name'] == 'Find Lead in FreeCRM by Telegram ID':
        n['parameters'] = {
            'method': 'GET',
            'url': "={{ ($env.FREECRM_API_URL || 'https://api.freecrm.com/api/1') + '/contacts/?filter=' + encodeURIComponent(JSON.stringify([{'and': [{'operator': 'eq', 'value': 'tg_' + $json.chatId, 'name': 'tags'}]}])) }}",
            'sendHeaders': True,
            'headerParameters': {
                'parameters': [
                    {'name': 'Authorization', 'value': "=Token {{ $env.FREECRM_TOKEN }}"},
                    {'name': 'Content-Type', 'value': 'application/json'}
                ]
            },
            'options': {}
        }
        n['continueOnFail'] = True
        n['notes'] = 'Searches client in FreeCRM by Telegram Chat ID'
    
    # Update Log Promo node to a fast code node
    elif n['name'] == 'Log Promo Confirmation':
        n['type'] = 'n8n-nodes-base.code'
        n['typeVersion'] = 2
        n['parameters'] = {
            'jsCode': """const input = $('Router & Normalizer').first()?.json || {};
const chatId = input.chatId;
const userName = input.userName || 'Клиент';

return [{
  json: {
    chatId,
    userName,
    promoApplied: true,
    discountCode: 'BOTIFY-PROMO-20'
  }
}];"""
        }
        n['notes'] = 'Applies 20% discount and issues promo code'
    
    # Update Query Broadcast Audience node
    elif n['name'] == 'Query FreeCRM Broadcast Audience':
        n['parameters'] = {
            'method': 'GET',
            'url': "={{ ($env.FREECRM_API_URL || 'https://api.freecrm.com/api/1') + '/contacts/?limit=100' }}",
            'sendHeaders': True,
            'headerParameters': {
                'parameters': [
                    {'name': 'Authorization', 'value': "=Token {{ $env.FREECRM_TOKEN }}"},
                    {'name': 'Content-Type', 'value': 'application/json'}
                ]
            },
            'options': {}
        }
        n['continueOnFail'] = True
        n['notes'] = 'Queries audience contacts from FreeCRM'
    
    # Update Format Broadcast Preview code
    elif n['name'] == 'Format Broadcast Preview':
        n['parameters']['jsCode'] = """const res = $json.response || $json;
const contacts = Array.isArray(res.results) ? res.results : (Array.isArray($json.result) ? $json.result : []);

let totalRecipients = 0;
if (Array.isArray(contacts)) {
  for (const c of contacts) {
    if (Array.isArray(c.tags) && c.tags.some(t => (t.name || t || '').toString().startsWith('tg_'))) {
      totalRecipients++;
    }
  }
}

if (totalRecipients === 0 && contacts.length > 0) totalRecipients = contacts.length;

const text = $('Broadcast Router').first()?.json?.broadcastText || '🔥 Exclusive Botify Offer';
const previewText = `📢 <b>Подтверждение широковещательной рассылки</b>\\n━━━━━━━━━━━━━━━━━━━━\\n` +
  `👥 <b>Аудитория (FreeCRM):</b> <code>${totalRecipients} контактов</code>\\n\\n` +
  `📝 <b>Текст рассылки:</b>\\n<i>${text}</i>\\n━━━━━━━━━━━━━━━━━━━━\\n` +
  `Для запуска отправьте команду: <code>/send_broadcast YES</code>`;

return [{
  json: {
    previewText,
    totalRecipients,
    broadcastText: text
  }
}];"""
    
    # Update text mentions of Bitrix24 to FreeCRM
    dump = json.dumps(n.get('parameters', {}))
    if 'Bitrix24' in dump or 'Битрикс24' in dump:
        new_dump = dump.replace('Bitrix24', 'FreeCRM').replace('Битрикс24', 'FreeCRM')
        n['parameters'] = json.loads(new_dump)

wf_01['connections'] = remap_connections(wf_01['connections'], node_rename_map)

with open(path_01, 'w', encoding='utf-8') as f:
    json.dump([wf_01], f, ensure_ascii=False, indent=2)
print('✅ Updated Workflow 01 (01_Botify_Telegram_Main_Bot.json)')
