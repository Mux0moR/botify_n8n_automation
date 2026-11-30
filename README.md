# 🚀 Botify: Enterprise AI-Powered Telegram Automation Platform

[![n8n Version](https://img.shields.io/badge/n8n-v2.x-EA4B71?style=for-the-badge&logo=n8n)](https://n8n.io)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker)](https://docker.com)
[![Google Gemini](https://img.shields.io/badge/Google_Gemini-3.5_Flash-4285F4?style=for-the-badge&logo=google)](https://ai.google.dev)
[![Bitrix24 CRM](https://img.shields.io/badge/Bitrix24-REST_API-00AEEF?style=for-the-badge)](https://bitrix24.com)
[![DevSecOps](https://img.shields.io/badge/Security-Zero--Trust_Hardened-success?style=for-the-badge&logo=shield)](https://github.com)
[![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

An enterprise-grade, autonomous Telegram conversational agent and CRM integration suite built on **n8n**, **Google Gemini**, and **Bitrix24 CRM**. 

Designed for high-reliability lead qualification, multimodal audio/video note processing, file ingestion directly into CRM timelines, automated deduplication, personalized audience broadcasting, and zero-downtime disaster recovery.

---

## 📑 Table of Contents
- [Architecture Overview](#-architecture-overview)
- [Core Workflows](#-core-workflows)
- [Key Engineering Features](#-key-engineering-features)
  - [1. Multimodal AI Processing (Gemini Flash)](#1-multimodal-ai-processing-gemini-flash)
  - [2. CRM Deduplication & Decision Engine](#2-crm-deduplication--decision-engine)
  - [3. Interactive CRM Broadcast Console](#3-interactive-crm-broadcast-console)
  - [4. Automated Marketing & News Pipelines](#4-automated-marketing--news-pipelines)
  - [5. System Incident Handling & DevOps CI/CD](#5-system-incident-handling--devops-cicd)
- [Quick Start & Deployment](#-quick-start--deployment)
  - [Prerequisites](#prerequisites)
  - [Environment Variables (.env)](#environment-variables-env)
  - [Running with Docker](#running-with-docker)
  - [Importing Workflows](#importing-workflows)
- [Automated Backup & Disaster Recovery](#-automated-backup--disaster-recovery)
- [DevSecOps & Security Hardening](#-devsecops--security-hardening)
- [License & Author](#-license--author)

---

## 🏗 Architecture Overview

The system employs a micro-workflow architecture decoupled into 6 specialized workflows, operating inside Docker with strict memory constraints (`--max-old-space-size=512`) and zero single points of failure:

```mermaid
flowchart TD
    subgraph Client Contour
        TG_User["👤 Client (Telegram)"]
        TG_Admin["👥 Management Team (Telegram Group)"]
    end

    subgraph Edge & Security
        CF["Cloudflare Zero Trust Tunnel"]
        ReverseProxy["TLS Termination & Rate Limiter"]
    end

    subgraph n8n Workflow Engine [Docker Container: n8n]
        WF01["01: Telegram Core Router & Multimodal AI Agent"]
        WF02["02: Bitrix24 CRM Deduplication & Lead Sync"]
        WF03["03: Interactive CRM Broadcast Engine"]
        WF04["04: Google Sheets Campaign Engine"]
        WF05["05: News Broadcast Engine"]
        WF06["06: Global System Error & Incident Handler"]
    end

    subgraph External APIs & Services
        Gemini["Google Gemini Flash STT / AI Model"]
        Bitrix24["Bitrix24 CRM (REST API & Timelines)"]
        Sheets["Google Sheets (CSV Campaigns / News)"]
    end

    TG_User <-->|Webhook / TLS| CF
    TG_Admin <-->|Interactive /broadcast| CF
    CF --> ReverseProxy --> WF01

    WF01 -->|Audio / Video Note| Gemini
    Gemini -->|Transcribed Text| WF01

    WF01 -->|Captured Lead / Document Payload| WF02
    WF01 -->|Promo Callback| WF04
    WF01 -->|News Callback| WF05
    WF01 -->|Interactive /broadcast Preview| WF03

    WF02 <-->|crm.lead.list / add / update / comment| Bitrix24
    WF02 -->|Structured Lead Alert| TG_Admin

    WF03 <-->|Fetch Audience & Batch Dispatch| Bitrix24
    WF03 -->|Personalized Broadcast| TG_User
    WF03 -->|Delivery Audit Report| TG_Admin

    WF04 <-->|Fetch Active Promos| Sheets
    WF05 <-->|Fetch News Feed| Sheets

    WF01 -.->|On Failure| WF06
    WF02 -.->|On Failure| WF06
    WF03 -.->|On Failure| WF06
    WF04 -.->|On Failure| WF06
    WF05 -.->|On Failure| WF06
    WF06 -->|Incident Alert with Exec URL| TG_Admin
```

---

## 📦 Core Workflows

| # | Workflow File | Description | Core Nodes |
| :-: | :--- | :--- | :--- |
| **01** | [`workflows/01_Botify_Telegram_Main_Bot.json`](file:///home/ingvar/Documents/ZeroCoder/N8N_Course/FINAL/PRACTICUM/01/workflows/01_Botify_Telegram_Main_Bot.json) | **Main Bot Core:** Handles Telegram webhooks, routing, voice/video note transcription (Gemini STT), document ingestion (up to 5 MB), AI consultation with dialog memory buffer, and interactive menus. | `Telegram Trigger`, `Code (Router & Normalizer)`, `Route Switcher`, `AI Agent`, `Google Gemini Model`, `Simple Memory`, `HTTP Request (Gemini STT)`, `Execute Workflow` |
| **02** | [`workflows/02_Botify_Bitrix24_CRM_Lead_Sync.json`](file:///home/ingvar/Documents/ZeroCoder/N8N_Course/FINAL/PRACTICUM/01/workflows/02_Botify_Bitrix24_CRM_Lead_Sync.json) | **CRM Sync & Deduplication:** Pre-flight read-before-write, E.164 phone normalization, contact qualification, active lead timeline updates, and repeat customer recognition (`IS_RETURN_CUSTOMER: "Y"`). | `Execute Workflow Trigger`, `HTTP Request (crm.lead.list)`, `Code (Decision Engine)`, `Switch by Action`, `HTTP Request (crm.lead.add / update / comment)`, `Telegram Alert` |
| **03** | [`workflows/03_Botify_Telegram_Broadcast_Engine.json`](file:///home/ingvar/Documents/ZeroCoder/N8N_Course/FINAL/PRACTICUM/01/workflows/03_Botify_Telegram_Broadcast_Engine.json) | **CRM Broadcast Engine:** Interactive `/broadcast <text>` manager console, real-time Bitrix24 audience calculation, interactive HTML preview, rate limiting (1 msg/sec), and executive delivery report. | `Execute Workflow Trigger`, `Manual Trigger`, `HTTP Request (Bitrix24)`, `Code (Personalize & Deduplicate)`, `Telegram (Send)`, `Wait (Rate Limit)`, `Code (Aggregate Report)` |
| **04** | [`workflows/04_Botify_Google_Sheets_Campaign_Engine.json`](file:///home/ingvar/Documents/ZeroCoder/N8N_Course/FINAL/PRACTICUM/01/workflows/04_Botify_Google_Sheets_Campaign_Engine.json) | **Promotional Campaign Engine:** Parses published Google Sheets CSV, date-window filtering, customer name substitution (`{name}`), and promo discount redemption directly into CRM. | `Execute Workflow Trigger`, `HTTP Request (CSV)`, `Code (Date Filter)`, `Telegram (Send Campaign)`, `Wait` |
| **05** | [`workflows/05_Botify_News_Broadcast_Engine.json`](file:///home/ingvar/Documents/ZeroCoder/N8N_Course/FINAL/PRACTICUM/01/workflows/05_Botify_News_Broadcast_Engine.json) | **News Broadcast Engine:** Published CSV news parser, active timeframe verification, dynamic markdown generation, and redirect buttons (`[🌐 Read More]`). | `Execute Workflow Trigger`, `HTTP Request (CSV)`, `Code (Date & Format)`, `Telegram (Send News)`, `Wait` |
| **06** | [`workflows/06_Botify_System_Error_Handler.json`](file:///home/ingvar/Documents/ZeroCoder/N8N_Course/FINAL/PRACTICUM/01/workflows/06_Botify_System_Error_Handler.json) | **Global Incident Handler:** Catches unhandled exceptions across all 5 production workflows via `Error Trigger`, generating instant alerts with direct links to the failed execution ID in n8n. | `Error Trigger`, `Code (Format Error Alert)`, `Telegram (Send Incident Alert)` |

---

## 🌟 Key Engineering Features

### 1. Multimodal AI Processing (Gemini Flash)
- **Voice Notes & Video Circles:** Audio streams are extracted in Base64 and transcribed verbatim via `gemini-3.5-flash-lite` without requiring heavy external speech servers.
- **Tone of Voice & Anti-Jailbreak Guardrails:** The autonomous AI Agent is instructed with a comprehensive knowledge base, pricing bounds ($350–$1,200+), and strict jailbreak immunity (resisting "ignore previous instructions" or developer-mode injection attacks).
- **Project Document Intake:** Documents (PDF, DOCX, XLSX, TXT) up to 5 MB are downloaded, verified for binary integrity, and forwarded directly to the client's Bitrix24 card timeline without wasting LLM tokens on binary data.

### 2. CRM Deduplication & Decision Engine
- **ITU-T E.164 Phone Normalization:** Automatically standardizes international and domestic telephone formats into strict `+<country><digits>` notation (e.g. `+15550192834` or `+79991234567`).
- **Contact Qualification Rule:** A CRM lead card is created **only** when verifiable contact details (phone or email) are present. Inquiries lacking contacts trigger a polite conversational prompt without cluttering the CRM database.
- **Intelligent Routing (`UPDATE_ACTIVE` vs `CREATE_REPEAT` vs `CREATE_NEW`):**
  - If a lead with status *In Progress* (`STATUS_SEMANTIC_ID: "P"`) exists, new messages and uploaded files are appended to its existing timeline (`crm.timeline.comment.add`).
  - If previous leads are closed/won, a new lead is flagged with `IS_RETURN_CUSTOMER: "Y"` to prioritize returning revenue.
  - New prospects trigger an instant lead creation and notification to the sales group.

### 3. Interactive CRM Broadcast Console
- **Two-Phase Intent Execution:** An administrator runs `/broadcast <message>` in the management group.
- **Pre-Flight Audience Audit:** The bot queries Bitrix24 for all leads having an active Telegram Chat ID (`UF_CRM_TG_CHAT_ID`), renders an interactive preview with markdown-to-HTML translation, and computes estimated runtime.
- **Admin Confirmation:** Sending is triggered only upon pressing `[🚀 Launch Broadcast]` or aborted via `[❌ Cancel]`.
- **Throttling & Error Resilience:** Delivery runs at 1 message/sec (`Wait` node) with `continueOnFail: true` to prevent API bans.
- **Executive Audit Report:** Upon completion, an aggregate summary (Total, Delivered, Blocked, Runtime) is posted to the management channel.

---

## 🚀 Quick Start & Deployment

### Prerequisites
- Linux Server (Ubuntu 22.04+ LTS / Debian 12) or local Docker Desktop.
- Docker Engine `>= 24.0` and Docker Compose.
- Telegram Bot Token from [@BotFather](https://t.me/BotFather).
- Bitrix24 Incoming Webhook with `crm` permissions.
- Google Gemini API Key from [Google AI Studio](https://aistudio.google.com).

### Environment Variables (.env)
Copy the example environment template and fill in your production credentials:
```bash
cp .env.example .env
chmod 600 .env
```

Key environment configuration:
```ini
# Telegram Configuration
TELEGRAM_BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrsTUVwxyz
TELEGRAM_ADMIN_CHAT_ID=123456789             # Personal Admin Chat ID
TELEGRAM_ADMIN_GROUP_ID=-1001234567890       # Official Authorized Admin Group ID

# Bitrix24 CRM Webhook URL
BITRIX_WEBHOOK_URL=https://your-domain.bitrix24.com/rest/1/webhook-token

# Google Gemini API
GEMINI_API_KEY=AIzaSy...

# n8n Core Settings
N8N_PORT=5678
N8N_HOST=0.0.0.0
N8N_PROTOCOL=https
WEBHOOK_URL=https://your-bot-domain.com
N8N_DEFAULT_BINARY_DATA_MODE=filesystem
N8N_BLOCK_ENV_ACCESS_IN_NODE=false
NODE_OPTIONS="--max-old-space-size=512"
```

### Running with Docker
```bash
docker run -d \
  --name n8n \
  --restart unless-stopped \
  -p 5678:5678 \
  --env-file .env \
  -v n8n_data:/home/node/.n8n \
  docker.n8n.io/n8nio/n8n:latest
```

### Importing Workflows
Import all 6 production workflows into your n8n container:
```bash
for file in workflows/0*.json; do
  docker cp "${file}" n8n:/tmp/wf.json
  docker exec n8n n8n import:workflow --input=/tmp/wf.json
  docker exec n8n rm -f /tmp/wf.json
done

# Restart n8n to load workflows into memory
docker restart n8n
```

---

## 💾 Automated Backup & Disaster Recovery

The project includes an enterprise-grade automated backup and disaster recovery pipeline designed for VPS environments:

```
scripts/
├── backup.sh    # Atomic SQLite snapshot, formatted workflow exports, 7-day rotation, Git auto-commit
└── restore.sh   # Safe container stop, database injection, lock file cleanup, health check
```

### 1. Manual or Cron Backup
```bash
# Execute immediate hot backup
./scripts/backup.sh
```
- **Hot Atomic Snapshot:** Uses SQLite `VACUUM INTO` for zero-downtime consistency.
- **Workflow Archival:** Dumps formatted individual JSONs for Git version control.
- **Git Synchronization:** Automatically stages, commits, and pushes changes to the remote Git repository.
- **Telegram Alert:** Dispatches an executive status card to the DevOps admin.

### 2. Scheduled Cron Setup (Daily at 03:00 AM)
```bash
crontab -e
# Add the following entry:
0 3 * * * /path/to/project/scripts/backup.sh >> /var/log/n8n_backup.log 2>&1
```

### 3. Disaster Recovery / One-Command Restore
```bash
# Restore from the latest available backup
./scripts/restore.sh -y

# Or specify a target archive
./scripts/restore.sh backups/n8n_backup_2026-11-13_13-49-02.tar.gz -y
```

---

## 🛡 DevSecOps & Security Hardening

- **Zero-Trust Boundary:** Workflows run inside an unprivileged Docker container (`node` user, UID 1000). Host access is strictly walled off.
- **Secret Isolation:** API tokens and credentials are exclusively injected via `.env` and never hardcoded in workflow definitions or committed to version control.
- **DoS & OOM Protection:** Node.js memory is bounded to 512 MB (`--max-old-space-size=512`). Binary attachments are stored on the filesystem and capped at 5 MB per payload.
- **Rate-Limiting Protection:** Broadcast engines enforce strict 1 msg/sec pacing with `continueOnFail: true` to avoid Telegram API rate penalties (`HTTP 429 Too Many Requests`).
- **Data Sovereignty (152-FZ / GDPR):** 100% of customer communications, files, and database records remain on your own private VPS. Zero telemetry or contact storage in third-party builders.

---

## 👨‍💻 Author & Engineering Positioning

**Ingvar Kraemer** (`googyaipro` / `Mux0moR`)  
*Lead Automation Engineer / Senior AI Systems Architect / DevSecOps Engineer*  
- **Contacts:** Telegram: [@CyberPope](https://t.me/CyberPope) | Email: `kramario@mail.ru`
- **Certified Cybersecurity Specialist 2.0:** Linux Hardening, AppSec (OWASP Top 10), Network Security, SOC Wazuh, Penetration Testing.

---

## 📄 License
This project is licensed under the [MIT License](LICENSE) — free for commercial and private enterprise use.
