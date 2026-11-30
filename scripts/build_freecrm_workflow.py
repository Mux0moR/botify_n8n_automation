#!/usr/bin/env python3
import json

wf = {
  "updatedAt": "2026-11-19T18:00:00.000Z",
  "createdAt": "2026-11-02T11:16:48.101Z",
  "id": "7zLCTKZX4qkarIJs",
  "name": "02_Botify_FreeCRM_Lead_Sync",
  "description": "Интеллектуальная синхронизация с FreeCRM.com (антидублирование, повторные сделки, загрузка вложений, ведение заметок и E.164 телефония)",
  "active": True,
  "isArchived": False,
  "nodes": [],
  "connections": {},
  "settings": {
    "executionOrder": "v1",
    "binaryMode": "separate",
    "errorWorkflow": "b071fyErr0rHand1r"
  }
}

engine_code = """const input = $('Execute Workflow Trigger').first().json;
const token = $('Authenticate FreeCRM').first().json.response?.token || $env.FREECRM_TOKEN;

const contactRes = $('Search Existing Contacts in FreeCRM').first().json.response || {};
const existingContacts = Array.isArray(contactRes.results) ? contactRes.results : [];

const dealRes = $('Search Existing Deals in FreeCRM').first().json.response || {};
const existingDeals = Array.isArray(dealRes.results) ? dealRes.results : [];

const rawText = (input.text || input.caption || input.projectBrief || '').trim();

function extractE164Phone(text) {
    if (!text) return '';
    const patterns = [
        /\\+7[\\s\\-()]*\\d{3}[\\s\\-()]*\\d{3}[\\s\\-()]*\\d{2}[\\s\\-()]*\\d{2}/,
        /(?:^|[^\\d\\+])8[\\s\\-()]*\\d{3}[\\s\\-()]*\\d{3}[\\s\\-()]*\\d{2}[\\s\\-()]*\\d{2}(?:[^\\d]|$)/,
        /(?:^|[^\\d\\+])9\\d{2}[\\s\\-()]*\\d{3}[\\s\\-()]*\\d{2}[\\s\\-()]*\\d{2}(?:[^\\d]|$)/,
        /\\+[1-9][\\d\\s\\-()]{6,20}\\b/
    ];
    for (const pattern of patterns) {
        const match = text.match(pattern);
        if (!match) continue;
        const rawMatch = match[0].trim();
        const digits = rawMatch.replace(/\\D/g, '');
        if (digits.length === 10 && digits.startsWith('9')) return `+7${digits}`;
        if (digits.length === 11 && /^[78]/.test(digits)) return `+7${digits.slice(1)}`;
        if (rawMatch.startsWith('+') && digits.length >= 7 && digits.length <= 15) return `+${digits}`;
    }
    return '';
}

function normalizePhone(raw) {
    if (!raw || raw === 'Not specified') return '';
    return extractE164Phone(String(raw));
}

let phone = input.phone ? normalizePhone(input.phone) : extractE164Phone(rawText);

const emailMatch = rawText.match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}/);
let email = input.email || (emailMatch ? emailMatch[0].trim().toLowerCase() : '');
if (email && !email.includes('@')) email = '';

const clientName = input.clientName || input.userName || 'Клиент';
const tgChatId = String(input.chatId || input.userId || '');
const tgUsername = (input.username || input.userName || '').replace(/^@/, '');

function hasTag(tagsArray, tagToMatch) {
    if (!Array.isArray(tagsArray)) return false;
    return tagsArray.some(t => {
        const val = typeof t === 'string' ? t : (t.name || t.id || '');
        return val.toLowerCase() === tagToMatch.toLowerCase();
    });
}

// 1. Strictly find existing contact for THIS user
const existingContact = existingContacts.find(c => {
    if (tgChatId && hasTag(c.tags, `tg_${tgChatId}`)) return true;
    if (tgChatId && typeof c.description === 'string' && c.description.includes(tgChatId)) return true;
    if (phone) {
        if (typeof c.phone === 'string' && normalizePhone(c.phone) === phone) return true;
        if (Array.isArray(c.phone) && c.phone.some(p => normalizePhone(p.value || p) === phone)) return true;
    }
    if (email) {
        if (typeof c.email === 'string' && c.email.toLowerCase() === email) return true;
        if (Array.isArray(c.email) && c.email.some(e => (e.value || e).toLowerCase() === email)) return true;
        if (Array.isArray(c.channels) && c.channels.some(ch => ch.channel_type === 'Email' && (ch.value || '').toLowerCase() === email)) return true;
    }
    return false;
}) || null;

// 2. Strictly find active deal for THIS user
const userDeals = existingDeals.filter(d => {
    if (tgChatId && hasTag(d.tags, `tg_${tgChatId}`)) return true;
    if (existingContact && Array.isArray(d.contacts) && d.contacts.some(c => c.id === existingContact.id)) return true;
    return false;
});

const activeDeal = userDeals.find(d => !['Won', 'Lost', 'Closed', 'Archived'].includes(d.stage)) || null;

let knownPhone = phone;
let knownEmail = email;

if (!knownPhone && existingContact) {
    if (typeof existingContact.phone === 'string' && existingContact.phone) {
        knownPhone = normalizePhone(existingContact.phone);
    } else if (Array.isArray(existingContact.phone) && existingContact.phone.length > 0) {
        knownPhone = normalizePhone(existingContact.phone[0].value);
    }
}

if (!knownEmail && existingContact && Array.isArray(existingContact.channels)) {
    const emChan = existingContact.channels.find(c => c.channel_type === 'Email');
    if (emChan && emChan.value) knownEmail = emChan.value;
}

const hasContacts = !!(knownPhone || knownEmail);
const isAttachment = !!(input.isAttachment || input.isDocument || input.isPhoto || input.isAudio);
const fileName = input.fileName || 'Вложение';
const fileSize = input.fileSize || 0;
const sizeKb = Math.round(fileSize / 1024);
const caption = input.caption || input.text || input.projectBrief || '';

let action;
const isExplicitLead = input.route === 'LEAD_PHONE_SUBMITTED' || input.route === 'LEAD_START' || !!(phone || email);

if (isExplicitLead) {
    if (existingContact) {
        action = 'CREATE_REPEAT';
    } else {
        action = 'CREATE_NEW';
    }
} else if (activeDeal) {
    action = 'UPDATE_ACTIVE';
} else if (existingContact || userDeals.length > 0) {
    action = 'CREATE_REPEAT';
} else if (isAttachment) {
    action = 'CREATE_NEW';
} else {
    action = 'NEED_CONTACTS';
}

const contactSummary = [knownPhone, knownEmail].filter(Boolean).join(' / ') || 'Не указаны';

let userResponseText = '';
let managerAlertText = '';

const noteContent = `💬 Заявка из Telegram (@one_bot_for_business_bot)\\n👤 Клиент: ${clientName} (@${tgUsername || 'n/a'})\\n📱 Телефон: ${knownPhone || 'Не указан'}\\n📧 Email: ${knownEmail || 'Не указан'}\\n✈️ Chat ID: ${tgChatId}\\n💼 Бриф: ${caption}\\n💰 Бюджет: ${input.budgetEstimate ? input.budgetEstimate + ' ₽' : 'По запросу'}${isAttachment ? `\\n📎 Файл: ${fileName} (${sizeKb} KB)` : ''}`;

if (action === 'CREATE_NEW') {
    if (isAttachment && !hasContacts) {
        userResponseText = `✅ Спасибо, ${clientName}! Ваш файл «${fileName}» успешно принят и зарегистрирован в заявке #{DEAL_ID}.\\n\\n📱 Для оперативной связи со специалистом, пожалуйста, укажите ваш контактный номер телефона или email.`;
    } else {
        userResponseText = `✅ Спасибо, ${clientName}! Ваша заявка #{DEAL_ID} успешно зарегистрирована.\\n\\nНаш ведущий специалист свяжется с вами в ближайшее время для обсуждения деталей проекта. 🚀`;
    }
    managerAlertText = `💼 <b>Новый лид в FreeCRM: #{DEAL_ID}</b>\\n\\n👤 <b>Клиент:</b> ${clientName} (@${tgUsername || 'n/a'})\\n📱 <b>Телефон:</b> ${knownPhone || 'Не указан'}\\n📧 <b>Email:</b> ${knownEmail || 'Не указан'}\\n💰 <b>Бюджет:</b> ${input.budgetEstimate ? input.budgetEstimate + ' ₽' : 'По запросу'}\\n📝 <b>Задача:</b> ${caption}\\n${isAttachment ? `📎 <b>Файл:</b> ${fileName} (${sizeKb} KB)\\n` : ''}\\n🔗 <a href="https://ui.freecrm.com">Открыть карточку в FreeCRM</a>`;
} else if (action === 'CREATE_REPEAT') {
    userResponseText = `🎉 Рады снова вас видеть, ${clientName}! Ваша повторная заявка #{DEAL_ID} зарегистрирована в CRM.\\n\\nМенеджер уже приступает к обработке! 💼`;
    managerAlertText = `🔄 <b>Повторная заявка в FreeCRM: #{DEAL_ID}</b>\\n\\n👤 <b>Клиент:</b> ${clientName} (@${tgUsername || 'n/a'})\\n📱 <b>Телефон:</b> ${knownPhone || 'Не указан'}\\n📧 <b>Email:</b> ${knownEmail || 'Не указан'}\\n💰 <b>Бюджет:</b> ${input.budgetEstimate ? input.budgetEstimate + ' ₽' : 'По запросу'}\\n📝 <b>Задача:</b> ${caption}\\n${isAttachment ? `📎 <b>Файл:</b> ${fileName} (${sizeKb} KB)\\n` : ''}\\n🔗 <a href="https://ui.freecrm.com">Открыть карточку в FreeCRM</a>`;
} else if (action === 'UPDATE_ACTIVE') {
    userResponseText = `ℹ️ Информация и файлы успешно прикреплены к вашей текущей заявке #{DEAL_ID}. Наш менеджер уже уведомлён! ⚙️`;
    managerAlertText = `📝 <b>Дополнение к заявке в FreeCRM: #{DEAL_ID}</b>\\n\\n👤 <b>Клиент:</b> ${clientName} (@${tgUsername || 'n/a'})\\n📱 <b>Телефон:</b> ${knownPhone || 'Не указан'}\\n📧 <b>Email:</b> ${knownEmail || 'Не указан'}\\n💬 <b>Сообщение:</b> ${caption}\\n${isAttachment ? `📎 <b>Файл:</b> ${fileName} (${sizeKb} KB)\\n` : ''}\\n🔗 <a href="https://ui.freecrm.com">Открыть карточку в FreeCRM</a>`;
} else {
    // NEED_CONTACTS
    userResponseText = `📱 Для оформления заявки и связи со специалистом, пожалуйста, укажите ваш контактный номер телефона или email.`;
    managerAlertText = `⚠️ <b>Запрос контактов (незавершённая заявка)</b>\\n\\n👤 <b>Пользователь:</b> ${clientName} (@${tgUsername || 'n/a'})\\n✈️ <b>Chat ID:</b> ${tgChatId}\\n💬 <b>Текст:</b> ${caption}`;
}

const contactChannels = [];
if (tgUsername) contactChannels.push({ channel_type: 'Social', value: `@${tgUsername}` });
if (knownEmail) contactChannels.push({ channel_type: 'Email', value: knownEmail });

const contactPayload = {
    first_name: clientName,
    last_name: '(Telegram)',
    phone: knownPhone || undefined,
    tags: [`tg_${tgChatId}`, 'botify_lead'],
    description: `Telegram Client @${tgUsername || 'n/a'} (ID: ${tgChatId})`,
    channels: contactChannels
};

const dealTitle = (action === 'CREATE_REPEAT' ? 'Повторная заявка TG: ' : 'Лид Telegram: ') + clientName + (knownPhone ? ` (${knownPhone})` : (isAttachment ? ` (Файл: ${fileName})` : ''));

const dealPayload = {
    title: dealTitle,
    stage: 'Prospect',
    amount: Number(input.budgetEstimate) || 0,
    description: caption,
    tags: [`tg_${tgChatId}`, action === 'CREATE_REPEAT' ? 'botify_repeat' : 'botify_lead'],
    contacts: existingContact ? [{ id: existingContact.id }] : []
};

return [{
    json: {
        action,
        token,
        hasContacts,
        isRepeat: action === 'CREATE_REPEAT',
        existingContactId: existingContact ? existingContact.id : null,
        targetDealId: activeDeal ? activeDeal.id : null,
        targetContactId: existingContact ? existingContact.id : null,
        needContactUpdate: !!((phone && phone !== knownPhone) || (email && email !== knownEmail)),
        phone: knownPhone,
        email: knownEmail,
        clientName,
        tgChatId,
        tgUsername,
        contactPayload,
        dealPayload,
        noteText: noteContent,
        userResponseText,
        managerAlertText,
        isAttachment,
        fileName,
        fileSize,
        mimeType: input.mimeType || 'application/octet-stream',
        fileBase64: input.fileBase64 || ''
    }
}];"""

finalize_new_code = """const engine = $('Deduplication & Contact Decision Engine').first().json;
const dealId = $('FreeCRM Create Deal (New)').first().json.response.result.id || 'Created';
const shortId = dealId.split('-')[0].toUpperCase();

const userResponseText = engine.userResponseText.replace(/#{DEAL_ID}/g, `#${shortId}`);
const managerAlertText = engine.managerAlertText.replace(/#{DEAL_ID}/g, `#${shortId}`);

return [{
  json: {
    ...engine,
    leadId: dealId,
    shortId,
    userResponseText,
    managerAlertText
  }
}];"""

finalize_repeat_code = """const engine = $('Deduplication & Contact Decision Engine').first().json;
const dealId = $('FreeCRM Create Deal (Repeat)').first().json.response.result.id || 'Created';
const shortId = dealId.split('-')[0].toUpperCase();

const userResponseText = engine.userResponseText.replace(/#{DEAL_ID}/g, `#${shortId}`);
const managerAlertText = engine.managerAlertText.replace(/#{DEAL_ID}/g, `#${shortId}`);

return [{
  json: {
    ...engine,
    leadId: dealId,
    shortId,
    userResponseText,
    managerAlertText
  }
}];"""

finalize_active_code = """const engine = $('Deduplication & Contact Decision Engine').first().json;
const dealId = engine.targetDealId || 'Active';
const shortId = dealId.split('-')[0].toUpperCase();

const userResponseText = engine.userResponseText.replace(/#{DEAL_ID}/g, `#${shortId}`);
const managerAlertText = engine.managerAlertText.replace(/#{DEAL_ID}/g, `#${shortId}`);

return [{
  json: {
    ...engine,
    leadId: dealId,
    shortId,
    userResponseText,
    managerAlertText
  }
}];"""

finalize_nocontact_code = """const engine = $('Deduplication & Contact Decision Engine').first().json;
return [{
  json: {
    ...engine,
    leadId: null,
    shortId: null,
    userResponseText: engine.userResponseText,
    managerAlertText: engine.managerAlertText
  }
}];"""

prepare_upload_code = """const trigger = $('Execute Workflow Trigger').first();
const prev = $input.item.json;

let binaryData = trigger.binary?.data;

if (!binaryData && prev.fileBase64) {
    binaryData = {
        data: prev.fileBase64,
        mimeType: prev.mimeType || 'application/octet-stream',
        fileName: prev.fileName || 'attachment.dat'
    };
}

if (!binaryData) {
    throw new Error('No binary file data or base64 available for document upload');
}

if (!binaryData.fileName && prev.fileName) {
    binaryData.fileName = prev.fileName;
}
if (!binaryData.mimeType && prev.mimeType) {
    binaryData.mimeType = prev.mimeType;
}

return [{
    json: {
        ...prev,
        uploadDealId: prev.leadId,
        uploadFileName: prev.fileName || binaryData.fileName || 'document.dat',
        token: $('Authenticate FreeCRM').first().json.response?.token || $env.FREECRM_TOKEN
    },
    binary: {
        data: binaryData
    }
}];"""

format_post_upload_code = """const uploadRes = $json.response?.result;
const prev = $('Prepare Document Upload').first().json;

let alertText = prev.managerAlertText || '';
let docUri = uploadRes?._uri || null;
let docId = uploadRes?.id || null;

if (docUri) {
    alertText += `\\n📎 <a href="${docUri}">Открыть вложение в FreeCRM</a>`;
} else if ($json.error) {
    alertText += `\\n⚠️ <i>(Не удалось прикрепить файл в FreeCRM: ${$json.error?.message || 'ошибка загрузки'})</i>`;
}

return [{
    json: {
        ...prev,
        documentId: docId,
        documentUri: docUri,
        managerAlertText: alertText
    }
}];"""

return_result_code = """let finalData = null;
try { finalData = $('Format Post-Upload Data')?.first()?.json; } catch(e) {}
if (!finalData) {
  try { finalData = $('Finalize New Lead')?.first()?.json; } catch(e) {}
}
if (!finalData) {
  try { finalData = $('Finalize Repeat Lead')?.first()?.json; } catch(e) {}
}
if (!finalData) {
  try { finalData = $('Finalize Active Lead')?.first()?.json; } catch(e) {}
}
if (!finalData) {
  try { finalData = $('Finalize No Contact')?.first()?.json; } catch(e) {}
}
if (!finalData) {
  finalData = $('Deduplication & Contact Decision Engine')?.first()?.json || {};
}

return [{
  json: {
    action: finalData.action,
    leadId: finalData.leadId,
    shortId: finalData.shortId || null,
    documentId: finalData.documentId || null,
    documentUri: finalData.documentUri || null,
    hasContacts: finalData.hasContacts,
    isRepeat: finalData.isRepeat,
    phone: finalData.phone,
    email: finalData.email,
    userResponseText: finalData.userResponseText,
    managerAlertText: finalData.managerAlertText
  }
}];"""

nodes = [
  {
    "parameters": {},
    "id": "e2f1a001-node-trig-lead-001",
    "name": "Execute Workflow Trigger",
    "type": "n8n-nodes-base.executeWorkflowTrigger",
    "typeVersion": 1,
    "position": [0, 0],
    "notesInFlow": True,
    "notes": "Receives lead payload (text, contacts, files) from Main Bot or Voice/AI workflows"
  },
  {
    "parameters": {
      "method": "POST",
      "url": "https://api.freecrm.com/api/1/auth/",
      "sendHeaders": True,
      "headerParameters": {
        "parameters": [
          {
            "name": "Content-Type",
            "value": "application/json"
          }
        ]
      },
      "sendBody": True,
      "specifyBody": "json",
      "jsonBody": "={{ JSON.stringify({ email: $env.FREECRM_EMAIL || $env.FREECRM_USERNAME, password: $env.FREECRM_PASSWORD }) }}",
      "options": {}
    },
    "id": "freecrm-node-auth-001",
    "name": "Authenticate FreeCRM",
    "type": "n8n-nodes-base.httpRequest",
    "typeVersion": 4.2,
    "position": [220, 0],
    "notesInFlow": True,
    "retryOnFail": True,
    "maxTries": 3,
    "waitBetweenTries": 2000,
    "notes": "Obtains API token from FreeCRM.com"
  },
  {
    "parameters": {
      "method": "GET",
      "url": "https://api.freecrm.com/api/1/contacts/",
      "sendHeaders": True,
      "headerParameters": {
        "parameters": [
          {
            "name": "Authorization",
            "value": "=Token {{ $json.response.token || $env.FREECRM_TOKEN }}"
          },
          {
            "name": "Accept",
            "value": "application/json"
          }
        ]
      },
      "sendQuery": True,
      "queryParameters": {
        "parameters": [
          {
            "name": "limit",
            "value": "100"
          }
        ]
      },
      "options": {}
    },
    "id": "freecrm-node-search-contacts-001",
    "name": "Search Existing Contacts in FreeCRM",
    "type": "n8n-nodes-base.httpRequest",
    "typeVersion": 4.2,
    "position": [440, 0],
    "notesInFlow": True,
    "retryOnFail": True,
    "maxTries": 3,
    "waitBetweenTries": 2000,
    "notes": "Retrieves recent contacts to match by phone, email or Telegram chat ID"
  },
  {
    "parameters": {
      "method": "GET",
      "url": "https://api.freecrm.com/api/1/deals/",
      "sendHeaders": True,
      "headerParameters": {
        "parameters": [
          {
            "name": "Authorization",
            "value": "=Token {{ $('Authenticate FreeCRM').first().json.response.token || $env.FREECRM_TOKEN }}"
          },
          {
            "name": "Accept",
            "value": "application/json"
          }
        ]
      },
      "sendQuery": True,
      "queryParameters": {
        "parameters": [
          {
            "name": "limit",
            "value": "100"
          }
        ]
      },
      "options": {}
    },
    "id": "freecrm-node-search-deals-001",
    "name": "Search Existing Deals in FreeCRM",
    "type": "n8n-nodes-base.httpRequest",
    "typeVersion": 4.2,
    "position": [660, 0],
    "notesInFlow": True,
    "retryOnFail": True,
    "maxTries": 3,
    "waitBetweenTries": 2000,
    "notes": "Retrieves active deals to match ongoing orders"
  },
  {
    "parameters": {
      "jsCode": engine_code
    },
    "id": "freecrm-node-decision-engine-001",
    "name": "Deduplication & Contact Decision Engine",
    "type": "n8n-nodes-base.code",
    "typeVersion": 2,
    "position": [880, 0],
    "notesInFlow": True,
    "notes": "Core deduplication logic: decides between CREATE_NEW, CREATE_REPEAT, UPDATE_ACTIVE or NEED_CONTACTS"
  },
  {
    "parameters": {
      "rules": {
        "values": [
          {
            "conditions": {
              "options": {
                "caseSensitive": True,
                "leftValue": "",
                "typeValidation": "strict",
                "version": 2
              },
              "conditions": [
                {
                  "leftValue": "={{ $json.action }}",
                  "rightValue": "CREATE_NEW",
                  "operator": {
                    "type": "string",
                    "operation": "equals"
                  }
                }
              ],
              "combinator": "and"
            },
            "renameOutput": True,
            "outputKey": "CREATE_NEW"
          },
          {
            "conditions": {
              "options": {
                "caseSensitive": True,
                "leftValue": "",
                "typeValidation": "strict",
                "version": 2
              },
              "conditions": [
                {
                  "leftValue": "={{ $json.action }}",
                  "rightValue": "CREATE_REPEAT",
                  "operator": {
                    "type": "string",
                    "operation": "equals"
                  }
                }
              ],
              "combinator": "and"
            },
            "renameOutput": True,
            "outputKey": "CREATE_REPEAT"
          },
          {
            "conditions": {
              "options": {
                "caseSensitive": True,
                "leftValue": "",
                "typeValidation": "strict",
                "version": 2
              },
              "conditions": [
                {
                  "leftValue": "={{ $json.action }}",
                  "rightValue": "UPDATE_ACTIVE",
                  "operator": {
                    "type": "string",
                    "operation": "equals"
                  }
                }
              ],
              "combinator": "and"
            },
            "renameOutput": True,
            "outputKey": "UPDATE_ACTIVE"
          },
          {
            "conditions": {
              "options": {
                "caseSensitive": True,
                "leftValue": "",
                "typeValidation": "strict",
                "version": 2
              },
              "conditions": [
                {
                  "leftValue": "={{ $json.action }}",
                  "rightValue": "NEED_CONTACTS",
                  "operator": {
                    "type": "string",
                    "operation": "equals"
                  }
                }
              ],
              "combinator": "and"
            },
            "renameOutput": True,
            "outputKey": "NEED_CONTACTS"
          }
        ]
      },
      "options": {}
    },
    "id": "freecrm-node-switch-action-001",
    "name": "Switch by Action",
    "type": "n8n-nodes-base.switch",
    "typeVersion": 3.2,
    "position": [1100, 0],
    "notesInFlow": True,
    "notes": "Branches execution based on decision engine result"
  },
  {
    "parameters": {
      "method": "POST",
      "url": "https://api.freecrm.com/api/1/contacts/",
      "sendHeaders": True,
      "headerParameters": {
        "parameters": [
          {
            "name": "Authorization",
            "value": "=Token {{ $('Authenticate FreeCRM').first().json.response.token || $env.FREECRM_TOKEN }}"
          },
          {
            "name": "Content-Type",
            "value": "application/json"
          }
        ]
      },
      "sendBody": True,
      "specifyBody": "json",
      "jsonBody": "={{ JSON.stringify($json.contactPayload) }}",
      "options": {}
    },
    "id": "freecrm-node-create-contact-001",
    "name": "FreeCRM Create Contact",
    "type": "n8n-nodes-base.httpRequest",
    "typeVersion": 4.2,
    "position": [1360, -160],
    "notesInFlow": True,
    "retryOnFail": True,
    "maxTries": 3,
    "waitBetweenTries": 2000,
    "notes": "Creates a new contact card in FreeCRM"
  },
  {
    "parameters": {
      "method": "POST",
      "url": "https://api.freecrm.com/api/1/deals/",
      "sendHeaders": True,
      "headerParameters": {
        "parameters": [
          {
            "name": "Authorization",
            "value": "=Token {{ $('Authenticate FreeCRM').first().json.response.token || $env.FREECRM_TOKEN }}"
          },
          {
            "name": "Content-Type",
            "value": "application/json"
          }
        ]
      },
      "sendBody": True,
      "specifyBody": "json",
      "jsonBody": "={{ JSON.stringify({ ...$('Deduplication & Contact Decision Engine').first().json.dealPayload, contacts: [{ id: $json.response.result.id }] }) }}",
      "options": {}
    },
    "id": "freecrm-node-create-deal-new-001",
    "name": "FreeCRM Create Deal (New)",
    "type": "n8n-nodes-base.httpRequest",
    "typeVersion": 4.2,
    "position": [1580, -160],
    "notesInFlow": True,
    "retryOnFail": True,
    "maxTries": 3,
    "waitBetweenTries": 2000,
    "notes": "Creates new deal linked to created contact"
  },
  {
    "parameters": {
      "method": "POST",
      "url": "=https://api.freecrm.com/api/1/deals/{{ $json.response.result.id }}/notes/",
      "sendHeaders": True,
      "headerParameters": {
        "parameters": [
          {
            "name": "Authorization",
            "value": "=Token {{ $('Authenticate FreeCRM').first().json.response.token || $env.FREECRM_TOKEN }}"
          },
          {
            "name": "Content-Type",
            "value": "application/json"
          }
        ]
      },
      "sendBody": True,
      "specifyBody": "json",
      "jsonBody": "={{ JSON.stringify({ content: $('Deduplication & Contact Decision Engine').first().json.noteText, note: $('Deduplication & Contact Decision Engine').first().json.noteText }) }}",
      "options": {}
    },
    "id": "freecrm-node-add-note-new-001",
    "name": "FreeCRM Add Note (New Deal)",
    "type": "n8n-nodes-base.httpRequest",
    "typeVersion": 4.2,
    "position": [1800, -160],
    "notesInFlow": True,
    "retryOnFail": True,
    "maxTries": 3,
    "waitBetweenTries": 2000,
    "notes": "Adds timeline note to newly created deal"
  },
  {
    "parameters": {
      "jsCode": finalize_new_code
    },
    "id": "freecrm-node-fin-new-001",
    "name": "Finalize New Lead",
    "type": "n8n-nodes-base.code",
    "typeVersion": 2,
    "position": [2020, -160],
    "notesInFlow": True
  },
  {
    "parameters": {
      "method": "POST",
      "url": "https://api.freecrm.com/api/1/deals/",
      "sendHeaders": True,
      "headerParameters": {
        "parameters": [
          {
            "name": "Authorization",
            "value": "=Token {{ $('Authenticate FreeCRM').first().json.response.token || $env.FREECRM_TOKEN }}"
          },
          {
            "name": "Content-Type",
            "value": "application/json"
          }
        ]
      },
      "sendBody": True,
      "specifyBody": "json",
      "jsonBody": "={{ JSON.stringify($('Deduplication & Contact Decision Engine').first().json.dealPayload) }}",
      "options": {}
    },
    "id": "freecrm-node-create-deal-repeat-001",
    "name": "FreeCRM Create Deal (Repeat)",
    "type": "n8n-nodes-base.httpRequest",
    "typeVersion": 4.2,
    "position": [1360, -30],
    "notesInFlow": True,
    "retryOnFail": True,
    "maxTries": 3,
    "waitBetweenTries": 2000,
    "notes": "Creates repeat deal linked to existing contact"
  },
  {
    "parameters": {
      "method": "POST",
      "url": "=https://api.freecrm.com/api/1/deals/{{ $json.response.result.id }}/notes/",
      "sendHeaders": True,
      "headerParameters": {
        "parameters": [
          {
            "name": "Authorization",
            "value": "=Token {{ $('Authenticate FreeCRM').first().json.response.token || $env.FREECRM_TOKEN }}"
          },
          {
            "name": "Content-Type",
            "value": "application/json"
          }
        ]
      },
      "sendBody": True,
      "specifyBody": "json",
      "jsonBody": "={{ JSON.stringify({ content: $('Deduplication & Contact Decision Engine').first().json.noteText, note: $('Deduplication & Contact Decision Engine').first().json.noteText }) }}",
      "options": {}
    },
    "id": "freecrm-node-add-note-repeat-001",
    "name": "FreeCRM Add Note (Repeat Deal)",
    "type": "n8n-nodes-base.httpRequest",
    "typeVersion": 4.2,
    "position": [1580, -30],
    "notesInFlow": True,
    "retryOnFail": True,
    "maxTries": 3,
    "waitBetweenTries": 2000,
    "notes": "Adds timeline note to repeat deal"
  },
  {
    "parameters": {
      "jsCode": finalize_repeat_code
    },
    "id": "freecrm-node-fin-repeat-001",
    "name": "Finalize Repeat Lead",
    "type": "n8n-nodes-base.code",
    "typeVersion": 2,
    "position": [1800, -30],
    "notesInFlow": True
  },
  {
    "parameters": {
      "method": "POST",
      "url": "=https://api.freecrm.com/api/1/deals/{{ $json.targetDealId }}/notes/",
      "sendHeaders": True,
      "headerParameters": {
        "parameters": [
          {
            "name": "Authorization",
            "value": "=Token {{ $('Authenticate FreeCRM').first().json.response.token || $env.FREECRM_TOKEN }}"
          },
          {
            "name": "Content-Type",
            "value": "application/json"
          }
        ]
      },
      "sendBody": True,
      "specifyBody": "json",
      "jsonBody": "={{ JSON.stringify({ content: $json.noteText, note: $json.noteText }) }}",
      "options": {}
    },
    "id": "freecrm-node-add-note-active-001",
    "name": "FreeCRM Add Note (Active Deal)",
    "type": "n8n-nodes-base.httpRequest",
    "typeVersion": 4.2,
    "position": [1360, 100],
    "notesInFlow": True,
    "retryOnFail": True,
    "maxTries": 3,
    "waitBetweenTries": 2000,
    "notes": "Adds timeline note to active deal"
  },
  {
    "parameters": {
      "jsCode": finalize_active_code
    },
    "id": "freecrm-node-fin-active-001",
    "name": "Finalize Active Lead",
    "type": "n8n-nodes-base.code",
    "typeVersion": 2,
    "position": [1580, 100],
    "notesInFlow": True
  },
  {
    "parameters": {
      "jsCode": finalize_nocontact_code
    },
    "id": "freecrm-node-fin-nocontact-001",
    "name": "Finalize No Contact",
    "type": "n8n-nodes-base.code",
    "typeVersion": 2,
    "position": [1360, 240],
    "notesInFlow": True
  },
  {
    "parameters": {
      "conditions": {
        "options": {
          "caseSensitive": True,
          "leftValue": "",
          "typeValidation": "strict",
          "version": 3
        },
        "conditions": [
          {
            "id": "cond-has-attachment",
            "leftValue": "={{ !!$json.isAttachment && !!$json.leadId }}",
            "rightValue": True,
            "operator": {
              "type": "boolean",
              "operation": "true",
              "singleValue": True
            }
          }
        ],
        "combinator": "and"
      },
      "options": {}
    },
    "id": "freecrm-node-check-attachment-001",
    "name": "Check If Has Attachment",
    "type": "n8n-nodes-base.if",
    "typeVersion": 2.3,
    "position": [2240, 0],
    "notesInFlow": True,
    "notes": "Routes to document upload if incoming lead has an attached file"
  },
  {
    "parameters": {
      "jsCode": prepare_upload_code
    },
    "id": "freecrm-node-prep-upload-001",
    "name": "Prepare Document Upload",
    "type": "n8n-nodes-base.code",
    "typeVersion": 2,
    "position": [2460, -100],
    "notesInFlow": True,
    "notes": "Prepares binary data and deal association for FreeCRM document upload"
  },
  {
    "parameters": {
      "method": "POST",
      "url": "https://api.freecrm.com/api/1/documents/",
      "sendHeaders": True,
      "headerParameters": {
        "parameters": [
          {
            "name": "Authorization",
            "value": "=Token {{ $('Authenticate FreeCRM').first().json.response.token || $env.FREECRM_TOKEN }}"
          },
          {
            "name": "Accept",
            "value": "application/json"
          }
        ]
      },
      "sendBody": True,
      "contentType": "multipart-form-data",
      "bodyParameters": {
        "parameters": [
          {
            "parameterType": "formBinaryData",
            "name": "file",
            "inputDataFieldName": "data"
          },
          {
            "parameterType": "formData",
            "name": "title",
            "value": "={{ $json.uploadFileName || $json.fileName || 'Document' }}"
          },
          {
            "parameterType": "formData",
            "name": "deal",
            "value": "={{ $json.uploadDealId || $json.leadId }}"
          }
        ]
      },
      "options": {}
    },
    "id": "freecrm-node-upload-doc-001",
    "name": "FreeCRM Upload Document",
    "type": "n8n-nodes-base.httpRequest",
    "typeVersion": 4.2,
    "position": [2680, -100],
    "notesInFlow": True,
    "retryOnFail": True,
    "continueOnFail": True,
    "maxTries": 3,
    "waitBetweenTries": 2000,
    "notes": "Uploads attached file to FreeCRM and links it to deal"
  },
  {
    "parameters": {
      "jsCode": format_post_upload_code
    },
    "id": "freecrm-node-format-post-upload-001",
    "name": "Format Post-Upload Data",
    "type": "n8n-nodes-base.code",
    "typeVersion": 2,
    "position": [2900, -100],
    "notesInFlow": True,
    "notes": "Appends uploaded document link to manager alert"
  },
  {
    "parameters": {
      "chatId": "={{ $env.TELEGRAM_ADMIN_GROUP_ID }}",
      "text": "={{ $json.managerAlertText }}",
      "additionalFields": {
        "appendAttribution": False,
        "parse_mode": "HTML"
      }
    },
    "id": "bc238ea2-ba1a-4d37-9048-3a4c5ec45ff8",
    "name": "Notify Managers Chat",
    "type": "n8n-nodes-base.telegram",
    "typeVersion": 1.2,
    "position": [3120, 0],
    "notesInFlow": True,
    "retryOnFail": True,
    "continueOnFail": True,
    "maxTries": 3,
    "waitBetweenTries": 2000,
    "credentials": {
      "telegramApi": {
        "id": "c8fHh8dQVymNlyKk",
        "name": "one_bot_for_business"
      }
    },
    "notes": "Instant push notification to managers / admin console in Telegram"
  },
  {
    "parameters": {
      "jsCode": return_result_code
    },
    "id": "freecrm-node-return-result-001",
    "name": "Return Sub-Workflow Result",
    "type": "n8n-nodes-base.code",
    "typeVersion": 2,
    "position": [3340, 0],
    "notesInFlow": True,
    "notes": "Returns clean result to calling main workflow"
  }
]

connections = {
  "Execute Workflow Trigger": {
    "main": [
      [{"node": "Authenticate FreeCRM", "type": "main", "index": 0}]
    ]
  },
  "Authenticate FreeCRM": {
    "main": [
      [{"node": "Search Existing Contacts in FreeCRM", "type": "main", "index": 0}]
    ]
  },
  "Search Existing Contacts in FreeCRM": {
    "main": [
      [{"node": "Search Existing Deals in FreeCRM", "type": "main", "index": 0}]
    ]
  },
  "Search Existing Deals in FreeCRM": {
    "main": [
      [{"node": "Deduplication & Contact Decision Engine", "type": "main", "index": 0}]
    ]
  },
  "Deduplication & Contact Decision Engine": {
    "main": [
      [{"node": "Switch by Action", "type": "main", "index": 0}]
    ]
  },
  "Switch by Action": {
    "main": [
      [{"node": "FreeCRM Create Contact", "type": "main", "index": 0}],
      [{"node": "FreeCRM Create Deal (Repeat)", "type": "main", "index": 0}],
      [{"node": "FreeCRM Add Note (Active Deal)", "type": "main", "index": 0}],
      [{"node": "Finalize No Contact", "type": "main", "index": 0}]
    ]
  },
  "FreeCRM Create Contact": {
    "main": [
      [{"node": "FreeCRM Create Deal (New)", "type": "main", "index": 0}]
    ]
  },
  "FreeCRM Create Deal (New)": {
    "main": [
      [{"node": "FreeCRM Add Note (New Deal)", "type": "main", "index": 0}]
    ]
  },
  "FreeCRM Add Note (New Deal)": {
    "main": [
      [{"node": "Finalize New Lead", "type": "main", "index": 0}]
    ]
  },
  "Finalize New Lead": {
    "main": [
      [{"node": "Check If Has Attachment", "type": "main", "index": 0}]
    ]
  },
  "FreeCRM Create Deal (Repeat)": {
    "main": [
      [{"node": "FreeCRM Add Note (Repeat Deal)", "type": "main", "index": 0}]
    ]
  },
  "FreeCRM Add Note (Repeat Deal)": {
    "main": [
      [{"node": "Finalize Repeat Lead", "type": "main", "index": 0}]
    ]
  },
  "Finalize Repeat Lead": {
    "main": [
      [{"node": "Check If Has Attachment", "type": "main", "index": 0}]
    ]
  },
  "FreeCRM Add Note (Active Deal)": {
    "main": [
      [{"node": "Finalize Active Lead", "type": "main", "index": 0}]
    ]
  },
  "Finalize Active Lead": {
    "main": [
      [{"node": "Check If Has Attachment", "type": "main", "index": 0}]
    ]
  },
  "Finalize No Contact": {
    "main": [
      [{"node": "Notify Managers Chat", "type": "main", "index": 0}]
    ]
  },
  "Check If Has Attachment": {
    "main": [
      [{"node": "Prepare Document Upload", "type": "main", "index": 0}],
      [{"node": "Notify Managers Chat", "type": "main", "index": 0}]
    ]
  },
  "Prepare Document Upload": {
    "main": [
      [{"node": "FreeCRM Upload Document", "type": "main", "index": 0}]
    ]
  },
  "FreeCRM Upload Document": {
    "main": [
      [{"node": "Format Post-Upload Data", "type": "main", "index": 0}]
    ]
  },
  "Format Post-Upload Data": {
    "main": [
      [{"node": "Notify Managers Chat", "type": "main", "index": 0}]
    ]
  },
  "Notify Managers Chat": {
    "main": [
      [{"node": "Return Sub-Workflow Result", "type": "main", "index": 0}]
    ]
  }
}

wf["nodes"] = nodes
wf["connections"] = connections

# Save to workflows/02_Botify_FreeCRM_Lead_Sync.json and overwrite workflows/02_Botify_Bitrix24_CRM_Lead_Sync.json
with open('workflows/02_Botify_FreeCRM_Lead_Sync.json', 'w', encoding='utf-8') as f:
    json.dump([wf], f, ensure_ascii=False, indent=2)

with open('workflows/02_Botify_Bitrix24_CRM_Lead_Sync.json', 'w', encoding='utf-8') as f:
    json.dump([wf], f, ensure_ascii=False, indent=2)

print('Generated FreeCRM workflow files successfully!')
