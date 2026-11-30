# 📘 Comprehensive Technical Manual: Botify Telegram Bot & Bitrix24 CRM Integration on n8n

This document provides complete, production-grade technical documentation for deploying, configuring, and operating the **Botify** conversational AI automation suite integrated with **Bitrix24 CRM** on the **n8n** automation platform.

---

## 📑 Table of Contents

1. [High-Level Architecture](#1-high-level-architecture)
2. [Telegram Bot API Configuration](#2-telegram-bot-api-configuration)
   - [Client-Facing Bot Setup](#21-client-facing-bot-setup)
   - [Operations Alert Bot Setup](#22-operations-alert-bot-setup)
   - [Secure Webhook Registration](#23-secure-webhook-registration)
3. [Bitrix24 CRM Configuration](#3-bitrix24-crm-configuration)
   - [Inbound Webhook Creation](#31-inbound-webhook-creation)
   - [Custom Field Provisioning: `UF_CRM_TG_CHAT_ID`](#32-custom-field-provisioning-uf_crm_tg_chat_id)
   - [Bitrix24 REST API Reference](#33-bitrix24-rest-api-reference)
4. [Deduplication & Synchronization Logic](#4-deduplication--synchronization-logic)
   - [Strict Contact Validation & E.164 Normalization](#41-strict-contact-validation--e164-normalization)
   - [Open Lead Deduplication Engine](#42-open-lead-deduplication-engine)
   - [Repeat Customer Lifecycle Support](#43-repeat-customer-lifecycle-support)
   - [Drive Attachment & Brief Upload Protocol](#44-drive-attachment--brief-upload-protocol)
5. [n8n Credentials Management](#5-n8n-credentials-management)
6. [Environment Variables (`.env`)](#6-environment-variables-env)
7. [Comprehensive Verification & Testing Protocol](#7-comprehensive-verification--testing-protocol)
8. [Complete Node-by-Node Reference Across All 6 Workflows (86 Nodes)](#8-complete-node-by-node-reference-across-all-6-workflows-86-nodes)
   - [8.1. Workflow 01: Core Telegram Bot (43 Nodes)](#81-workflow-01-core-telegram-bot-43-nodes)
   - [8.2. Workflow 02: Bitrix24 CRM Sync Engine (15 Nodes)](#82-workflow-02-bitrix24-crm-sync-engine-15-nodes)
   - [8.3. Workflow 03: CRM Broadcast Engine (11 Nodes)](#83-workflow-03-crm-broadcast-engine-11-nodes)
   - [8.4. Workflow 04: Google Sheets Campaign Engine (7 Nodes)](#84-workflow-04-google-sheets-campaign-engine-7-nodes)
   - [8.5. Workflow 05: News Broadcast Engine (7 Nodes)](#85-workflow-05-news-broadcast-engine-7-nodes)
   - [8.6. Workflow 06: Global System Error Handler (3 Nodes)](#86-workflow-06-global-system-error-handler-3-nodes)
9. [Broadcast Management Console via Telegram Group (Workflows 01 & 03)](#9-broadcast-management-console-via-telegram-group-workflows-01--03)
10. [Message Formatting Standardization: Unified HTML Standard (`parse_mode: 'HTML'`)](#10-message-formatting-standardization-unified-html-standard-parse_mode-html)

---

## 1. High-Level Architecture

The Botify suite comprises 6 specialized, loosely coupled microservices deployed within n8n:

```mermaid
flowchart TD
    subgraph Telegram_Layer ["Telegram Interaction Layer"]
        ClientUser(["👤 Client / Prospect"]) <--> ClientBot["🤖 Client Bot @one_bot_for_business_bot"]
        ManagerChat["👥 Admin Group / Operations Chat"] <--> AlertBot["🚨 Alert Bot @Botify_Alert_Bot"]
    end

    subgraph N8N_Layer ["n8n Workflow Automation Platform"]
        ClientBot <--> W01["Workflow 01: Core Telegram Bot<br/>(Router, Menu, Gemini AI, Voice/Video, Briefs)"]
        W01 -->|Contact / Brief / Order| W02["Workflow 02: Bitrix24 CRM Sync<br/>(Deduplication, Repeat Orders, Bitrix Drive)"]
        W02 --> AlertBot
        W01 -.->|Promo Button| W04["Workflow 04: Promo Campaign Engine"]
        W01 -.->|News Button| W05["Workflow 05: News Broadcast Engine"]
        W03["Workflow 03: CRM Broadcast Engine"] -.-> ClientBot
        
        W01 -.->|Failure| W06["Workflow 06: Global Error Handler"]
        W02 -.->|Failure| W06
        W04 -.->|Failure| W06
        W05 -.->|Failure| W06
        W06 --> AlertBot
    end

    subgraph CRM_Layer ["Bitrix24 CRM Cloud"]
        W02 <--> B24_API["Bitrix24 REST API<br/>• crm.lead.list (Deduplication)<br/>• crm.lead.add (Creation)<br/>• crm.lead.update (Contact Updates)<br/>• crm.timeline.comment.add (Timeline & Drive)"]
    end
```

---

## 2. Telegram Bot API Configuration

### 2.1. Client-Facing Bot Setup
1. In Telegram, open the official **[@BotFather](https://t.me/BotFather)** bot.
2. Issue the `/newbot` command.
3. Set the display name: `Botify — Business Bot Automation`.
4. Set the bot username (must end in `bot`): e.g., `one_bot_for_business_bot`.
5. Securely record the generated **HTTP API Token** (e.g. `1234567890:AA...`).
6. Configure the official bot commands via `/setcommands`:
   ```text
   start - Main menu and solution catalog
   lead - Submit project brief and estimate request
   ```

### 2.2. Operations Alert Bot Setup
To separate customer-facing traffic from internal system alerts, maintain a dedicated alert bot:
1. In `@BotFather`, create a secondary bot: `Botify Alert Engine` (`@Botify_Alert_Bot`).
2. Record its API Token.
3. Retrieve your administrator user ID or operations group ID:
   - Send any message to **[@userinfobot](https://t.me/userinfobot)**.
   - Record your numeric ID (e.g., `123456789` for DMs or `-1001234567890` for supergroups).

### 2.3. Secure Webhook Registration
In production environments, register an HTTPS webhook secured with an `X-Telegram-Bot-Api-Secret-Token`:

```bash
curl -X POST "https://api.telegram.org/bot<CLIENT_BOT_TOKEN>/setWebhook" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://n8n.your-company.com/webhook/d4077310-xxxx-xxxx-xxxx-xxxxxxxxxxxx/webhook",
    "secret_token": "botify_webhook_secret_x9y8z7w6",
    "allowed_updates": ["message", "callback_query"]
  }'
```

---

## 3. Bitrix24 CRM Configuration

### 3.1. Inbound Webhook Creation
1. Sign in to your Bitrix24 portal with administrative privileges.
2. Navigate to **Developer** (or **Applications** → **Webhooks**).
3. Click **Add Webhook** → select **Inbound Webhook**.
4. Set the descriptive title: `n8n Telegram Bot Integration`.
5. Under **Assign Permissions**, enable the following scopes:
   * **CRM (`crm`)** — Create, query, and update leads, contacts, and timeline comments.
   * **Drive (`disk`)** — Upload technical documents and audio attachments to the CRM storage folder.
   * **Instant Messages (`im`, optional)** — For internal staff notifications.
6. Click **Save**.
7. Copy the generated **Webhook URL for REST API calls**:
   `https://your-domain.bitrix24.com/rest/1/a1b2c3d4e5f6g7h8/`

### 3.2. Custom Field Provisioning: `UF_CRM_TG_CHAT_ID`
To enable deterministic deduplication and client mapping between Telegram and Bitrix24:
1. In Bitrix24, navigate to **CRM** → **Settings** → **Form and Report Settings** → **Custom Fields**.
2. Select the **Lead** entity → click **Add Field**.
3. Configure the field parameters:
   * **Type:** `String`
   * **Field Label (User Facing):** `Telegram Chat ID`
   * **Field Code (System Name):** `UF_CRM_TG_CHAT_ID`
   * **Mandatory:** `No`
   * **Show in List:** `Yes`
4. Click **Save**.

### 3.3. Bitrix24 REST API Reference

| API Method | Function in Workflow | Key Parameters & Payload |
| :--- | :--- | :--- |
| `crm.lead.list` | Searches existing leads by Telegram Chat ID to prevent duplicate open tickets | `filter: { UF_CRM_TG_CHAT_ID: chatId }`, `order: { ID: "DESC" }`, `select: ["ID", "STATUS_SEMANTIC_ID", "PHONE", "EMAIL"]` |
| `crm.lead.add` | Registers new leads or records repeat orders | `fields: { TITLE, NAME, PHONE, EMAIL, UF_CRM_TG_CHAT_ID, IS_RETURN_CUSTOMER, COMMENTS, STATUS_ID: "NEW" }` |
| `crm.lead.update` | Appends verified contact details (phone/email) to existing open leads | `id: <leadId>`, `fields: { PHONE, EMAIL, COMMENTS }` |
| `crm.timeline.comment.add` | Appends event notes and files uploaded to Bitrix24 Drive | `fields: { ENTITY_ID: leadId, ENTITY_TYPE: "lead", COMMENT, FILES }` |
| `disk.folder.uploadfile` | Uploads binary attachments (PDF, DOCX, audio) directly to Bitrix24 storage | `id: <folderId>`, `data: { NAME: filename }`, `fileContent: [filename, base64]` |

---

## 4. Deduplication & Synchronization Logic

### 4.1. Strict Contact Validation & E.164 Normalization
To protect Bitrix24 from corrupted data and false positives:
- **International Standard (ITU-T E.164):**
  - International numbers with a `+` prefix (e.g. `+1 202 555 0123`, `+44 20 7946 0958`, `+49 30 123456`) are normalized into the standard format `+<country_code><number>` (7 to 15 digits).
  - Regional numbers (e.g., 11-digit numbers starting with `8` or `7`) are normalized to canonical `+7...`.
  - 10-digit un-prefixed numbers default to `+7...`.
  - Numbers with fewer than 7 or more than 15 digits are rejected as invalid.
- Extraction from conversational text utilizes bounded regular expressions to ensure order IDs, SKUs, and invoices are never misclassified as phone numbers.

### 4.2. Open Lead Deduplication Engine
When a user submits a request, Workflow 02 queries `crm.lead.list` filtering by `UF_CRM_TG_CHAT_ID`:
1. If an active lead exists in status `STATUS_SEMANTIC_ID == "P"` (In Progress / Open):
   - A new lead is **not** created.
   - Any newly supplied phone or email updates the existing record via `crm.lead.update`.
   - Any attachments or comments are logged directly to the lead's timeline via `crm.timeline.comment.add`.
2. The user receives an informative response confirming their existing ticket has been updated with the latest details.

### 4.3. Repeat Customer Lifecycle Support
If the user's previous lead was closed (`STATUS_SEMANTIC_ID` equals `S` for Won or `F` for Lost):
- The system recognizes the user as an existing client.
- A new lead is created with `IS_RETURN_CUSTOMER = "Y"`.
- The bot greets the client with a personalized "Welcome back!" message.

### 4.4. Drive Attachment & Brief Upload Protocol
- Files up to **5 MB** (PDF, DOCX, TXT, XLSX, images, and audio notes) sent by the user are downloaded via `telegram.getFile`.
- Workflow 02 encodes the binary buffer into Base64 and uploads it to Bitrix24 Drive via `disk.folder.uploadfile`.
- The generated file token is attached to the lead timeline comment, allowing sales engineers to review the project brief directly in CRM.

---

## 5. n8n Credentials Management

All access credentials in n8n are securely decoupled from workflow logic and stored in the encrypted Credentials vault:

| Credential Name in n8n | Node Type | Purpose |
| :--- | :--- | :--- |
| `Botify Client Telegram Bot` | `telegramApi` | Customer-facing bot handling messages, commands, and menus |
| `Botify Alerts Telegram Bot` | `telegramApi` | Internal operations alert bot dispatching manager notifications |
| `Google Gemini API Account` | `googlePalmApi` | Multimodal speech-to-text and AI consultation via Gemini Flash |

---

## 6. Environment Variables (`.env`)

The production container environment must include the following global parameters:

```bash
# Bitrix24 Inbound REST Webhook URL
BITRIX_WEBHOOK_URL=https://your-domain.bitrix24.com/rest/1/a1b2c3d4e5f6g7h8

# Telegram ID of the administrator or operations group for alert dispatch
TELEGRAM_ADMIN_CHAT_ID=-1001234567890

# Secret Token for Telegram Webhook Validation
TELEGRAM_WEBHOOK_SECRET=botify_webhook_secret_x9y8z7w6

# Automatic Execution & Binary Storage Pruning
EXECUTIONS_DATA_PRUNE=true
EXECUTIONS_DATA_MAX_AGE=168
EXECUTIONS_DATA_PRUNE_MAX_COUNT=50000
```

---

## 7. Comprehensive Verification & Testing Protocol

Execute the following test scenarios to certify system readiness:

1. **Navigation & Menu Rendering:**
   - Send `/start` to the bot.
   - Verify inline keyboard buttons: `💰 Pricing`, `📦 Solutions`, `📰 News`, `🎁 Special Offers`.
   - Confirm all responses are clean without automated platform footers.

2. **Attachment Without Contact Details (Junk Lead Prevention):**
   - Upload a test `.pdf` or `.docx` file without providing a phone number.
   - Verify that **no** empty lead is created in Bitrix24.
   - Ensure the bot requests valid contact details: *"Please provide your phone number or email so our team can link your materials."*

3. **Lead Registration & Notification:**
   - Submit a valid phone number: `+1 202 555 0123, need a custom Telegram bot for hotel booking`.
   - Verify Bitrix24: A new lead is registered with status `NEW`, phone `+12025550123`, and custom field `UF_CRM_TG_CHAT_ID` populated.
   - Verify Telegram: An operations alert card arrives in the admin group with a direct CRM link.

4. **Deduplication Verification:**
   - Without closing the open lead in Bitrix24, send an additional specification document to the bot.
   - Verify Bitrix24: A duplicate lead is **not** created.
   - Open the existing lead: Confirm the document is attached to the timeline as a comment.

5. **Repeat Order Processing:**
   - Transition the active lead to `Converted` (Won) or `Junk` (Lost).
   - Send a new inquiry to the bot with contact details.
   - Verify Bitrix24: A new lead is created with `IS_RETURN_CUSTOMER = "Y"`.
   - Ensure the bot responds with the repeat customer greeting.

---

## 8. Complete Node-by-Node Reference Across All 6 Workflows (86 Nodes)

### 8.1. Workflow 01: Core Telegram Bot (43 Nodes)
*File reference:* [`workflows/01_Botify_Telegram_Main_Bot.json`](file:///home/ingvar/Documents/ZeroCoder/N8N_Course/FINAL/PRACTICUM/01/workflows/01_Botify_Telegram_Main_Bot.json)

1. **`Telegram Trigger`** (`n8n-nodes-base.telegramTrigger`)  
   Listens for incoming Telegram webhook updates including messages (text, voice, video notes, photos, documents) and inline button callback queries (`callback_query`).
2. **`Router & Normalizer`** (`n8n-nodes-base.code`)  
   Central pipeline orchestrator. Normalizes Telegram update structures into a consistent JSON model:
   - **Multimodal Routing:** Voice messages (`msg.voice`) and circular video notes (`msg.video_note`) are routed to `VOICE_INPUT` for Gemini speech transcription.
   - **CRM File Ingestion:** Approved documents, images, and audio files under 5 MB are routed to `DOCUMENT_INPUT`.
   - **Media Guardrails:** Standard gallery videos (`msg.video`), animations (`msg.animation`), and files exceeding 5 MB are politely rejected (`FILE_REJECTED`).
   - **Contact Parsing:** Extracts international phone numbers (ITU-T E.164) and email addresses.
   - **Admin Broadcast Console:** Detects `/broadcast` and `/рассылка` commands. Validates administrative privileges (restricted to designated admin groups and authorized user IDs).
   - **Group Chat Quiet Mode:** Ignores conversational messages in supergroups that do not start with a slash command or button click.
3. **`Route Switch`** (`n8n-nodes-base.switch`)  
   Directs execution across 18 specialized operational branches.
4. **`Download Voice/Video`** (`n8n-nodes-base.telegram`)  
   Retrieves binary audio/video streams from the Telegram API via `fileId`.
5. **`Transcribe with Gemini Flash`** (`@n8n/n8n-nodes-langchain.googlePalm`)  
   Performs speech-to-text transcription via Google Gemini Flash with system prompts tuned for punctuation and terminology.
6. **`Prepare Voice Text for AI`** (`n8n-nodes-base.code`)  
   Formats transcribed speech and routes it to conversational intelligence.
7. **`Send Broadcast Help`** (`n8n-nodes-base.telegram`)  
   Dispatches the interactive Broadcast Management Console guide with demo buttons.
8. **`Send Broadcast Preview`** (`n8n-nodes-base.telegram`)  
   Renders the interactive broadcast preview with live recipient counts and `Launch` / `Cancel` inline buttons.
9. **`Cancel Broadcast Notice`** (`n8n-nodes-base.telegram`)  
   Acknowledges cancellation of pending broadcast campaigns.
10. **`Trigger Broadcast Engine`** (`n8n-nodes-base.executeWorkflow`)  
    Invokes Workflow 03 asynchronously to execute broadcast distribution.
11. **`Acknowledge Broadcast Started`** (`n8n-nodes-base.telegram`)  
    Confirms broadcast dispatch to the operations console.
12. **`Send Unauthorized Alert`** (`n8n-nodes-base.telegram`)  
    Warns unauthorized users attempting administrative commands.
13. **`File Rejection Notice`** (`n8n-nodes-base.telegram`)  
    Informs users when an unsupported file type or oversized document is sent.
14. **`Send Welcome Menu`** (`n8n-nodes-base.telegram`)  
    Renders the primary navigation menu with high-impact solution catalogs.
15. **`Send Solutions Catalog`** (`n8n-nodes-base.telegram`)  
    Displays agency solution packages and automation capabilities.
16. **`Send Pricing Guide`** (`n8n-nodes-base.telegram`)  
    Presents transparent pricing tiers ($350 – $1,200+) and commercial terms.
17. **`Send FAQ Menu`** (`n8n-nodes-base.telegram`)  
    Displays interactive accordion buttons for frequently asked questions.
18. **`Send FAQ Detail`** (`n8n-nodes-base.telegram`)  
    Answers specific technical questions (timelines, warranties, APIs).
19. **`Lead Intake Prompt`** (`n8n-nodes-base.telegram`)  
    Prompts the user for brief details and phone number submission.
20. **`Forward to CRM Engine`** (`n8n-nodes-base.executeWorkflow`)  
    Dispatches lead payloads to Workflow 02.
21. **`Lead Confirmation Notice`** (`n8n-nodes-base.telegram`)  
    Confirms lead receipt to the customer with an assigned inquiry ID.
22. **`AI Agent (Gemini Flash)`** (`@n8n/n8n-nodes-langchain.agent`)  
    Conversational agent equipped with Botify's knowledge base.
23. **`Format AI Response & Lead Data`** (`n8n-nodes-base.code`)  
    Sanitizes AI Markdown into Telegram-compatible HTML.
24. **`Send AI Answer`** (`n8n-nodes-base.telegram`)  
    Delivers intelligent consultative answers to user inquiries.
25–43. **Auxiliary Routing & Keyboard Nodes:**  
    Provide button routing, callback handling, and sub-workflow bridges.

---

### 8.2. Workflow 02: Bitrix24 CRM Sync Engine (15 Nodes)
*File reference:* [`workflows/02_Botify_Bitrix24_CRM_Lead_Sync.json`](file:///home/ingvar/Documents/ZeroCoder/N8N_Course/FINAL/PRACTICUM/01/workflows/02_Botify_Bitrix24_CRM_Lead_Sync.json)

1. **`Execute Workflow Trigger`** (`n8n-nodes-base.executeWorkflowTrigger`)  
   Receives normalized lead payloads from Workflow 01.
2. **`Check Lead in Bitrix24`** (`n8n-nodes-base.httpRequest`)  
   Executes `crm.lead.list` filtered by `UF_CRM_TG_CHAT_ID`.
3. **`Analyze CRM Search Results`** (`n8n-nodes-base.code`)  
   Evaluates lead existence and status semantics (`P` = Open, `S`/`F` = Closed).
4. **`Decision: Lead Exists?`** (`n8n-nodes-base.if`)  
   Branches between updating existing records vs. creating new leads.
5. **`Create Lead in Bitrix24`** (`n8n-nodes-base.httpRequest`)  
   Invokes `crm.lead.add` with normalized contact details and UTM tags.
6. **`Update Contact in Lead`** (`n8n-nodes-base.httpRequest`)  
   Appends new phone numbers or emails to existing open leads via `crm.lead.update`.
7. **`Check If File Attached`** (`n8n-nodes-base.if`)  
   Detects whether binary documents or specifications were included.
8. **`Download Telegram File`** (`n8n-nodes-base.telegram`)  
   Downloads binary attachment data from Telegram API.
9. **`Convert File to Base64`** (`n8n-nodes-base.code`)  
   Converts file buffers into Base64 format for Bitrix24 Drive REST upload.
10. **`Upload File to Bitrix24 Disk`** (`n8n-nodes-base.httpRequest`)  
    Invokes `disk.folder.uploadfile` to store the document.
11. **`Attach File to Lead Timeline`** (`n8n-nodes-base.httpRequest`)  
    Links the uploaded document to the lead's timeline via `crm.timeline.comment.add`.
12. **`Add Text Comment to Timeline`** (`n8n-nodes-base.httpRequest`)  
    Logs text inquiries or notes to the CRM lead history.
13. **`Format Alert for Team`** (`n8n-nodes-base.code`)  
    Constructs a detailed HTML notification card for operations managers.
14. **`Notify Managers Chat`** (`n8n-nodes-base.telegram`)  
    Dispatches real-time alerts to the internal team chat with deep links to CRM.
15. **`Format Response for Core Bot`** (`n8n-nodes-base.code`)  
    Returns confirmation status (`isNewLead`, `leadId`, `isReturnCustomer`) to Workflow 01.

---

### 8.3. Workflow 03: CRM Broadcast Engine (11 Nodes)
*File reference:* [`workflows/03_Botify_Telegram_Broadcast_Engine.json`](file:///home/ingvar/Documents/ZeroCoder/N8N_Course/FINAL/PRACTICUM/01/workflows/03_Botify_Telegram_Broadcast_Engine.json)

1. **`Execute Workflow Trigger`** (`n8n-nodes-base.executeWorkflowTrigger`)  
   Receives broadcast parameters (`broadcastPayloadText`, `adminChatId`, `targetSegment`).
2. **`Fetch Leads from Bitrix24`** (`n8n-nodes-base.httpRequest`)  
   Queries `crm.lead.list` for contacts with populated `UF_CRM_TG_CHAT_ID`.
3. **`Format Audience & Personalize Messages`** (`n8n-nodes-base.code`)  
   - Deduplicates recipients by unique `UF_CRM_TG_CHAT_ID`.
   - Replaces `{name}` with client names from Bitrix24.
   - Sets `hasAudience: false` if no eligible recipients are found.
4. **`Check If Audience Available`** (`n8n-nodes-base.if`)  
   Validates audience count before dispatching messages.
5. **`Send Empty Audience Notice to Admin`** (`n8n-nodes-base.telegram`)  
   Alerts the admin if no matching leads with Telegram IDs exist.
6. **`Send Personalized Broadcast`** (`n8n-nodes-base.telegram`)  
   Dispatches broadcast messages with interactive call-to-action buttons. Configured with `continueOnFail: true`, `retryOnFail: true`, `maxTries: 3` to withstand transient network drops.
7. **`Rate Limiter Wait`** (`n8n-nodes-base.wait`)  
   Enforces a 1-second delay between dispatches to maintain compliance with Telegram Bot API limits.
8. **`Aggregate Delivery Stats & Format Report`** (`n8n-nodes-base.code`)  
   Runs once after broadcast completion:
   - Aggregates delivered vs. failed messages.
   - Calculates campaign execution duration.
   - Generates an executive delivery report.
9. **`Send Summary Report to Admin`** (`n8n-nodes-base.telegram`)  
   Posts the delivery summary back to the admin management console.

---

### 8.4. Workflow 04: Google Sheets Campaign Engine (7 Nodes)
*File reference:* [`workflows/04_Botify_Google_Sheets_Campaign_Engine.json`](file:///home/ingvar/Documents/ZeroCoder/N8N_Course/FINAL/PRACTICUM/01/workflows/04_Botify_Google_Sheets_Campaign_Engine.json)

1. **`Execute Workflow Trigger`** (`n8n-nodes-base.executeWorkflowTrigger`)  
   Triggered on-demand from the bot's `🎁 Special Offers` menu button or marketing timers.
2. **`Fetch Google Sheets CSV`** (`n8n-nodes-base.httpRequest`)  
   Downloads promotional campaign spreadsheets in CSV format.
3. **`Parse CSV & Filter by Date`** (`n8n-nodes-base.code`)  
   Filters campaigns for currently active date ranges (`start_date <= today <= end_date`).
4. **`Personalize for Client`** (`n8n-nodes-base.code`)  
   Generates promotional message templates with discount codes.
5. **`Send Campaign Broadcast`** (`n8n-nodes-base.telegram`)  
   Delivers the promotional card with an interactive `Claim Discount` inline button.

---

### 8.5. Workflow 05: News Broadcast Engine (7 Nodes)
*File reference:* [`workflows/05_Botify_News_Broadcast_Engine.json`](file:///home/ingvar/Documents/ZeroCoder/N8N_Course/FINAL/PRACTICUM/01/workflows/05_Botify_News_Broadcast_Engine.json)

1. **`Execute Workflow Trigger`** (`n8n-nodes-base.executeWorkflowTrigger`)  
   Invoked by the `📰 News & Tech` menu action or scheduled digests.
2. **`Fetch Google Sheets News CSV`** (`n8n-nodes-base.httpRequest`)  
   Retrieves published news articles from Google Sheets / CSV templates.
3. **`Parse News CSV & Filter by Date`** (`n8n-nodes-base.code`)  
   Extracts the most recent relevant news release.
4. **`Format News Message`** (`n8n-nodes-base.code`)  
   Renders HTML formatting (`<b>title</b>`, bullet points, and article URLs).
5. **`Send News Broadcast`** (`n8n-nodes-base.telegram`)  
   Sends the digest with a `Read More` external link button and `Back to Menu` navigation.

---

### 8.6. Workflow 06: Global System Error Handler (3 Nodes)
*File reference:* [`workflows/06_Botify_System_Error_Handler.json`](file:///home/ingvar/Documents/ZeroCoder/N8N_Course/FINAL/PRACTICUM/01/workflows/06_Botify_System_Error_Handler.json)

1. **`Error Trigger`** (`n8n-nodes-base.errorTrigger`)  
   Catches unhandled runtime exceptions across all active workflows.
2. **`Format Error Alert`** (`n8n-nodes-base.code`)  
   Constructs a diagnostic incident card containing workflow name, node name, error message, and direct n8n execution URL.
3. **`Send Error Alert to Telegram`** (`n8n-nodes-base.telegram`)  
   Dispatches a high-priority red incident card to the DevOps notification chat.

---

## 9. Broadcast Management Console via Telegram Group (Workflows 01 & 03)

Marketing and sales operations can trigger CRM broadcasts directly from the administrative Telegram supergroup.

### 9.1. Setup & Authorization
1. Create a private group (e.g., **"Botify Broadcast Console"**).
2. Add your bot to the group and promote it to Administrator (or disable Group Privacy via `/setprivacy` in `@BotFather`).
3. Ensure the group ID (e.g. `-1001234567890`) is authorized in Workflow 01's routing logic.

### 9.2. Broadcast Workflow & Commands
- **Interactive Console Guide:** Send `/broadcast` without arguments. The bot displays syntax rules and dynamic tags (`{name}`).
- **Initiate Broadcast:** Send:
  ```text
  /broadcast Hello, {name}! This is a reminder from Botify. Claim your 20% automation discount before Friday!
  ```
- **Interactive Preview Card:** The bot displays a live preview modal with exact CRM recipient counts and confirmation buttons:
  - `🚀 Launch Broadcast` (`callback_data: broadcast_confirm`)
  - `❌ Cancel` (`callback_data: broadcast_cancel`)
- **Automated Delivery Report:** Upon campaign completion, Workflow 03 posts an executive delivery breakdown (total sent, successful, failed, duration) directly into the group.

---

## 10. Message Formatting Standardization: Unified HTML Standard (`parse_mode: 'HTML'`)

Across all 6 production workflows, all outgoing Telegram messages strictly use **HTML** (`parse_mode: 'HTML'`).

### 10.1. Why Markdown Fails in Production Telegram Bots
- **Special Characters in Dynamic Data:** Usernames (`@cyber_pope`), file names (`spec_v2_final.pdf`), email addresses (`dev_lead@domain.com`), and underscores cause Telegram's Markdown parser to crash:
  ```text
  400 Bad Request: can't parse entities: Character '_' is reserved and must be escaped with the preceding '\'
  ```
- **Cascade Workflow Interruption:** An unhandled parse error halts execution, leaving CRM leads uncreated and customer messages undelivered.

### 10.2. Advantages of the HTML Standard
1. **Determinism:** Characters such as `_`, `*`, `~`, `|`, and `@` are parsed as normal text without escaping.
2. **Standardized Tags:**
   - Bold: `<b>text</b>`
   - Italic: `<i>text</i>`
   - Monospace: `<code>text</code>`
   - Preformatted Code: `<pre><code>code block</code></pre>`
   - Hyperlinks: `<a href="URL">text</a>`
3. **HTML Sanitization Helper:**
   ```javascript
   function escapeHtml(str) {
     return String(str)
       .replace(/&/g, '&amp;')
       .replace(/</g, '&lt;')
       .replace(/>/g, '&gt;')
       .replace(/"/g, '&quot;')
       .replace(/'/g, '&#39;');
   }
   ```
4. **AI Markdown-to-HTML Converter:**
   In `Format AI Response & Lead Data`, raw Markdown from Gemini is converted into valid HTML tags:
   ```javascript
   safe = safe.replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>');
   safe = safe.replace(/(^|[\s.,!?;:(])\*([^\*\n]+)\*([\s.,!?;:)]|$)/g, '$1<b>$2</b>$3');
   ```

### 10.3. Standardization Matrix Across All 6 Workflows

| Workflow | Outgoing Telegram Nodes | Parse Mode | Production Status |
| :--- | :--- | :--- | :--- |
| **Workflow 01 (Core Bot)** | 19 Telegram Nodes (Menu, Solutions, Pricing, FAQ, Briefs, Broadcast) | `parse_mode: 'HTML'` | ✅ 100% Standardized |
| **Workflow 02 (CRM Sync)** | `Notify Managers Chat` | `parse_mode: 'HTML'` | ✅ 100% Standardized |
| **Workflow 03 (Broadcast Engine)** | `Send Personalized Broadcast`, `Send Summary Report`, `Send Empty Audience Notice` | `parse_mode: 'HTML'` | ✅ 100% Standardized |
| **Workflow 04 (Campaign Engine)** | `Send Campaign Broadcast` | `parse_mode: 'HTML'` | ✅ 100% Standardized |
| **Workflow 05 (News Broadcast)** | `Send News Broadcast` | `parse_mode: 'HTML'` | ✅ 100% Standardized |
| **Workflow 06 (Error Handler)** | `Send Error Alert to Telegram` | `parse_mode: 'HTML'` | ✅ 100% Standardized |
