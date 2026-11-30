# 🤖 Project Specification & Execution Plan: "Botify" Intelligent Telegram Automation Suite on n8n

---

## 1. Solution Concept & Enterprise Architecture

**Botify** specializes in end-to-end conversational AI and workflow automation for businesses. Accordingly, the agency's primary operational bot must serve as a flagship showcase of technological excellence, multi-modal intelligence, CRM synchronization, and bulletproof infrastructure reliability.

### High-Level System Architecture

```mermaid
flowchart TD
    User([👤 Telegram User / Prospect]) <--> TG[Telegram Bot API]
    TG <--> N8N_Router["Workflow 01: Core Telegram Bot<br/>(Router, Menu, FAQ, Multimodal AI, Lead Intake)"]
    
    subgraph n8n Platform
        N8N_Router --> StateDB[(Client Storage / Google Sheets / SQLite)]
        N8N_Router --> AI_FAQ["Gemini Flash LLM / Botify Knowledge Base"]
        N8N_Router --> N8N_CRM["Workflow 02: Bitrix24 CRM Lead Sync Engine"]
        N8N_Broadcast["Workflow 03: CRM Broadcast Engine"] --> StateDB
        N8N_Broadcast --> TG
        N8N_Router -.-> W04["Workflow 04: Google Sheets Campaign Engine"]
        N8N_Router -.-> W05["Workflow 05: News Broadcast Engine"]
        W01_W05 -.->|On Failure| W06["Workflow 06: Centralized System Error Handler"]
    end
    
    subgraph Bitrix24 CRM
        N8N_CRM --> B24_Lead["Lead Registration & Deduplication: crm.lead.add"]
        N8N_CRM --> B24_Disk["Disk Attachment Upload: crm.timeline.comment.add"]
    end
    
    subgraph Operational Monitoring
        N8N_CRM --> ManagerChat["👥 Internal Operations Chat / Admin Group"]
        W06 --> ManagerChat
        N8N_Broadcast --> ManagerChat
    end
```

---

## 2. Microservice Decomposition (6 Production Workflows)

Rather than maintaining an unmanageable monolithic workflow, Botify's architecture is decomposed into **6 specialized, loosely-coupled microservices**:

### Workflow 01: Core Telegram Bot (`01_Botify_Telegram_Main_Bot.json`)
* **Trigger:** Telegram Trigger listening for incoming messages, commands, and inline button callback queries (`callback_query`).
* **Key Functions:**
  * Router & Normalizer handling text, voice notes, video circles, document attachments, photos, and group chats.
  * Interactive inline keyboards:
    * 📦 Services & Solutions (Ready-made bots, custom AI pipelines, n8n automation).
    * 💰 Transparent Tiered Pricing ($350 – $1,200+).
    * ❓ Knowledge Base & FAQ with Gemini Flash multimodal reasoning.
    * 📝 Interactive Lead Intake & Brief generator.
    * 💬 Live agent handoff.
  * Voice & Video Note transcription powered by Google Gemini multimodal API.
  * File and document ingestion up to 5 MB with automatic delivery to Bitrix24.
  * Broadcast Management Console for operations staff (`/broadcast <text>`).

### Workflow 02: Bitrix24 CRM Lead Sync Engine (`02_Botify_Bitrix24_CRM_Lead_Sync.json`)
* **Trigger:** Sub-workflow execution from Workflow 01 or HTTP Webhook.
* **Key Functions:**
  * ITU-T E.164 phone number normalization and email parsing.
  * CRM deduplication via `crm.lead.list` against custom field `UF_CRM_TG_CHAT_ID`.
  * Open lead updating vs. repeat customer (`IS_RETURN_CUSTOMER = "Y"`) lifecycle management.
  * Base64 file upload directly into Bitrix24 Drive and lead timeline comments.
  * Real-time notifications dispatched to the internal operations Telegram group.

### Workflow 03: CRM Broadcast Engine (`03_Botify_Telegram_Broadcast_Engine.json`)
* **Trigger:** Invoked on-demand by admins from the Telegram group via `/broadcast` or scheduled drip campaigns.
* **Key Functions:**
  * Lead retrieval from Bitrix24 filtered by valid Telegram Chat IDs.
  * Strict deduplication per individual customer ID.
  * Client name personalization (`{name}` substitution).
  * Rate-limited delivery (1 msg/sec) with socket timeout resilience (`retryOnFail: true`, `maxTries: 3`).
  * Real-time executive delivery report posted back to the admin management console.

### Workflow 04: Google Sheets Campaign Engine (`04_Botify_Google_Sheets_Campaign_Engine.json`)
* **Trigger:** Invoked by user menu actions (`🎁 Special Offers`) or automated marketing cron triggers.
* **Key Functions:**
  * Pulls live promotional campaigns from Google Sheets / CSV templates.
  * Filters offers dynamically based on date validity (`start_date <= today <= end_date`).
  * Delivers interactive promotional cards with one-click discount redemption.

### Workflow 05: News Broadcast Engine (`05_Botify_News_Broadcast_Engine.json`)
* **Trigger:** Invoked by user menu actions (`📰 News & Tech`) or weekly content digests.
* **Key Functions:**
  * Pulls industry insights, case studies, and updates from Google Sheets / CSV templates.
  * Renders HTML-formatted cards with deep links to technical publications.

### Workflow 06: Centralized System Error Handler (`06_Botify_System_Error_Handler.json`)
* **Trigger:** Global Error Trigger listening to all execution failures across the workspace.
* **Key Functions:**
  * Captures runtime stack traces, offending node IDs, and execution parameters.
  * Formats high-priority incident cards with one-click links to the failed n8n execution UI.
  * Dispatches emergency notifications to the DevOps team in Telegram.

---

## 3. Bitrix24 REST API Integration Specification

For maximum stability and zero-token-expiration overhead, Botify utilizes **Bitrix24 Inbound Webhooks**.

* **Base Endpoint:** `https://<portal>.bitrix24.com/rest/<user_id>/<webhook_token>/`
* **Transport:** HTTPS POST with JSON payload.
* **Lead Creation Payload (`crm.lead.add`):**
```json
{
  "fields": {
    "TITLE": "Telegram Lead: {{ $json.client_name }}",
    "NAME": "{{ $json.client_name }}",
    "SOURCE_ID": "OTHER",
    "SOURCE_DESCRIPTION": "Telegram Bot (@one_bot_for_business_bot)",
    "PHONE": [
      {
        "VALUE": "{{ $json.phone }}",
        "VALUE_TYPE": "WORK"
      }
    ],
    "EMAIL": [
      {
        "VALUE": "{{ $json.email }}",
        "VALUE_TYPE": "WORK"
      }
    ],
    "UF_CRM_TG_CHAT_ID": "{{ $json.chat_id }}",
    "COMMENTS": "Username: {{ $json.username }}\nService Inquiry: {{ $json.service }}\nBrief / Note: {{ $json.comment }}",
    "OPENED": "Y",
    "STATUS_ID": "NEW"
  },
  "params": {
    "REGISTER_SONET_EVENT": "Y"
  }
}
```

---

## 4. Engineering Delivery Plan (10 Working Days)

| Timeline | Milestone | Key Deliverables | Verification Standard |
| :---: | :--- | :--- | :--- |
| **Day 1** | **Architecture & Security Foundations** | • BotFather bot provisioning and command configuration.<br>• VPS hardening, Docker Compose setup with memory reservations.<br>• Bitrix24 webhook registration with `crm` and `disk` scopes. | Credentials securely isolated in n8n; server memory baseline verified. |
| **Day 2–3** | **Core Bot & Multimodal Routing (Workflow 01)** | • Telegram Trigger setup with token verification.<br>• FSM router for text, voice notes, video circles, and attachments.<br>• Gemini Flash multimodal integration for verbatim speech transcription. | Zero dropped messages; non-audio media gracefully routed. |
| **Day 4** | **Bitrix24 CRM Sync (Workflow 02)** | • Deduplication engine via `crm.lead.list`.<br>• E.164 phone normalization and validation.<br>• File base64 encoding and Bitrix24 Drive attachment. | Clean lead creation without duplicate open records. |
| **Day 5** | **Operations Alerts & Admin Console** | • Real-time manager alert cards with deep links to CRM.<br>• Admin group broadcast console with `/broadcast` parser and interactive confirmation modals. | Admins can safely preview and trigger broadcasts directly from Telegram. |
| **Day 6** | **AI Knowledge Base & Content Engines** | • FAQ inline keyboard and Gemini conversational fallback.<br>• Workflows 04 & 05 integration with Google Sheets CSV templates. | Accurate answers to agency questions; dynamic promotional discounts. |
| **Day 7** | **Broadcast Engine & Rate Limiting (Workflow 03)** | • Queue management with Telegram 1 msg/sec pacing.<br>• Socket drop error recovery (`retryOnFail: true`, `ECONNRESET` resilience).<br>• Post-campaign delivery report aggregation. | Delivery rates validated across test recipient lists. |
| **Day 8–9** | **DevOps, Disaster Recovery & Chaos Testing** | • Three-tier backup script deployment (`VACUUM INTO`, tarball, Git push).<br>• One-command restore verification (`scripts/restore.sh -y`).<br>• Error handling simulation (Workflow 06). | System restores in <60 seconds; error cards dispatched on failure. |
| **Day 10** | **Handover Package & Documentation** | • Production workflow export and GitHub repository synchronization.<br>• Technical manuals and administrative guides in US Business English.<br>• Client sign-off and SLA activation. | Full 4-contour delivery package verified. |
