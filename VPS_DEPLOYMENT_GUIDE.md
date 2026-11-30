# 🚀 Production Deployment Guide: n8n & Botify Telegram Bot on Linux VPS (1 vCPU / 1 GB RAM)

This guide provides exhaustive, battle-tested instructions for deploying n8n and the **Botify** automation suite on a budget-tier Linux VPS running **Ubuntu 22.04 / 24.04 LTS** using **Cloudflare** (Method 1 via Cloudflare Zero Trust Tunnel and Method 2 via Classic DNS Proxy + Caddy).

---

## 📑 Table of Contents

1. [Phase 0. Host OS Memory Optimization (1 GB RAM Profile)](#phase-0-host-os-memory-optimization-1-gb-ram-profile)
2. [Phase 1. Docker Engine & Docker Compose Installation](#phase-1-docker-engine--docker-compose-installation)
3. [Phase 2. n8n Configuration & V8 Memory Constraints](#phase-2-n8n-configuration--v8-memory-constraints)
4. [Method 1. Cloudflare Tunnel (Recommended: Zero Inbound Ports)](#method-1-cloudflare-tunnel-recommended-zero-inbound-ports)
5. [Method 2. Cloudflare DNS Proxy ("Orange Cloud") + Caddy Web Server](#method-2-cloudflare-dns-proxy-orange-cloud--caddy-web-server)
6. [Phase 3. Workflow Import & Automated Publication](#phase-3-workflow-import--automated-publication)
7. [Phase 4. System Monitoring & Resource Telemetry](#phase-4-system-monitoring--resource-telemetry)

---

## Phase 0. Host OS Memory Optimization (1 GB RAM Profile)

Establish an SSH connection to your server:
```bash
ssh root@YOUR_SERVER_IP
```

### 0.1. System Package Update
```bash
apt update && apt upgrade -y
```

### 0.2. Swap Allocation (2 GB) — Out-Of-Memory (OOM) Protection
Without swap, a 1 GB RAM VPS will crash whenever V8 garbage collection or intensive JSON serialization occurs.
```bash
# 1. Allocate a 2 GB dedicated swap file
fallocate -l 2G /swapfile
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile

# 2. Persist swap in fstab for reboot persistence
echo '/swapfile none swap sw 0 0' >> /etc/fstab

# 3. Configure swappiness=15 (swap only inactive memory pages)
sysctl vm.swappiness=15
echo 'vm.swappiness=15' >> /etc/sysctl.conf
```

---

## Phase 1. Docker Engine & Docker Compose Installation

Install the official Docker Engine and modern Compose plugin:
```bash
# Install system prerequisites
apt install -y curl ca-certificates gnupg ufw

# Add Docker official GPG key
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc

# Add Docker repository
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
  tee /etc/apt/sources.list.d/docker.list > /dev/null

# Install Docker packages
apt update
apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Verify installation
docker --version
docker compose version
```

---

## Phase 2. n8n Configuration & V8 Memory Constraints

Create the project root directory:
```bash
mkdir -p /opt/n8n && cd /opt/n8n
```

### 2.1. Environment Configuration: `/opt/n8n/.env`
Replace `n8n.yourdomain.com` with your production domain or subdomain.
```bash
cat << 'EOF' > /opt/n8n/.env
# Domain & Webhook Routing
DOMAIN_NAME=n8n.yourdomain.com
N8N_HOST=n8n.yourdomain.com
N8N_PROTOCOL=https
WEBHOOK_URL=https://n8n.yourdomain.com/
N8N_PROXY_HOPS=1

# Bitrix24 CRM REST Webhook Endpoint (Critical for Workflows 01-05)
BITRIX_WEBHOOK_URL=https://b24-xxxxxx.bitrix24.ru/rest/1/xxxxxxxxxxxxxxxx
N8N_BLOCK_ENV_ACCESS_IN_NODE=false

# Timezone
GENERIC_TIMEZONE=Europe/Moscow
TZ=Europe/Moscow

# V8 Memory Limit (Node.js Heap) — Critical for 1 GB RAM VPS!
NODE_OPTIONS="--max-old-space-size=512"

# Execution History Pruning (Saves up to 80% RAM & disk I/O)
EXECUTIONS_DATA_SAVE_ON_SUCCESS=none
EXECUTIONS_DATA_SAVE_ON_ERROR=all
EXECUTIONS_DATA_PRUNE=true
EXECUTIONS_DATA_MAX_AGE=48
EXECUTIONS_DATA_PRUNE_MAX_COUNT=500

# Telemetry & Security Hardening
N8N_DIAGNOSTICS_ENABLED=false
N8N_VERSION_NOTIFICATIONS_ENABLED=false
N8N_METRICS=false
EOF
chmod 600 /opt/n8n/.env
```

### 2.2. Service Definition: `/opt/n8n/docker-compose.yml`
```bash
cat << 'EOF' > /opt/n8n/docker-compose.yml
services:
  n8n:
    image: docker.n8n.io/n8nio/n8n:latest
    container_name: n8n
    restart: unless-stopped
    ports:
      - "127.0.0.1:5678:5678"
    env_file:
      - .env
    volumes:
      - n8n_data:/home/node/.n8n
    deploy:
      resources:
        limits:
          memory: 750M
        reservations:
          memory: 350M

volumes:
  n8n_data:
EOF
```

### 2.3. Launch Container Service
```bash
docker compose up -d
```
> n8n will initialize and bind strictly to the local loopback interface (`127.0.0.1:5678`). It remains inaccessible from the public internet until the reverse proxy or tunnel is configured.

---

## Method 1. Cloudflare Tunnel (Recommended: Zero Inbound Ports)

> **Key Architectural Benefits:**  
> • Consumes only **15–20 MB of RAM**.  
> • **No public inbound ports** required (ports 80 and 443 remain completely closed).  
> • Automated SSL certificate lifecycle managed by Cloudflare Edge.  
> • VPS IP address is completely shielded from internet scrapers and DDoS attacks.

```mermaid
flowchart LR
    Client["👤 Telegram API Client"] --> CloudflareEdge["☁️ Cloudflare Edge (SSL / DDoS Shield)"]
    CloudflareEdge -->|"Encrypted Tunnel (Port 7844 Outbound)"| Cloudflared["⚡ cloudflared Daemon (15 MB RAM)"]
    Cloudflared -->|"localhost:5678"| N8N["🤖 n8n Docker Container"]
```

### Step 1. Create a Cloudflare Tunnel via Zero Trust Dashboard
1. Log in to [dash.cloudflare.com](https://dash.cloudflare.com/) and select your account.
2. In the left navigation menu, open **Zero Trust** (select the Free tier if prompted).
3. Navigate to **Networks** → **Tunnels**.
4. Click **Add a tunnel** → select **Cloudflared** → click **Next**.
5. Assign a tunnel identifier (e.g., `vps-n8n-botify`) → click **Save tunnel**.

### Step 2. Install `cloudflared` on the VPS
In the Cloudflare dashboard, select **Debian / Ubuntu 64-bit**. Copy the generated command:
```bash
# Example command from Cloudflare Zero Trust:
curl -L --output cloudflared.deb https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb && \
dpkg -i cloudflared.deb && \
cloudflared service install eyJhIjoiMW...YOUR_SECRET_TOKEN...
```
The `cloudflared` daemon will install and register itself as an auto-restarting `systemd` service. The dashboard status will transition to **HEALTHY**.

### Step 3. Route Public Hostname to n8n
1. Click **Next** to proceed to the **Public Hostname** tab.
2. Fill out the routing parameters:
   - **Subdomain:** `n8n`
   - **Domain:** Select your registered domain (e.g., `yourdomain.com`).
   - **Path:** Leave blank.
   - **Type:** `HTTP`
   - **URL:** `localhost:5678`
3. Click **Save tunnel**.

### Step 4. Host Firewall Hardening (UFW)
Because the tunnel establishes an outbound encrypted connection, no inbound web ports are required:
```bash
# Enforce zero inbound exposure policy
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp
ufw --force enable
```

✅ **Verification:** Navigate to `https://n8n.yourdomain.com` in your browser. The initial n8n setup wizard should load securely over HTTPS.

---

## Method 2. Cloudflare DNS Proxy ("Orange Cloud") + Caddy Web Server

> **Architectural Overview:**  
> • Classic high-performance reverse proxy architecture.  
> • **Caddy** consumes only **~30 MB of RAM** and provisions automated Let's Encrypt certificates natively.

```mermaid
flowchart LR
    Client["👤 Telegram API Client"] --> CloudflareProxy["☁️ Cloudflare DNS Proxy (Orange Cloud)"]
    CloudflareProxy -->|"HTTPS:443"| Caddy["🌐 Caddy Server (30 MB RAM)"]
    Caddy -->|"reverse_proxy :5678"| N8N["🤖 n8n Docker Container"]
```

### Step 1. Configure Cloudflare DNS Records
1. In Cloudflare, navigate to **DNS** → **Records**.
2. Click **Add record**:
   - **Type:** `A`
   - **Name:** `n8n`
   - **IPv4 address:** Your VPS public IP.
   - **Proxy status:** **Proxied** (Orange Cloud active).
3. Click **Save**.

### Step 2. Configure Cloudflare SSL Settings
1. Navigate to **SSL/TLS** → **Overview**.
2. Set encryption mode to: **Full** (or **Full (Strict)**).
3. Navigate to **Network** → ensure the **WebSockets** toggle is set to **ON**.

### Step 3. Install Caddy on Ubuntu
```bash
apt install -y debian-keyring debian-archive-keyring apt-transport-https curl
curl -1sLF 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLF 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | tee /etc/apt/sources.list.d/caddy-stable.list
apt update
apt install -y caddy
```

### Step 4. Configure `/etc/caddy/Caddyfile`
```bash
cat << 'EOF' > /etc/caddy/Caddyfile
n8n.yourdomain.com {
    reverse_proxy 127.0.0.1:5678 {
        header_up Host {host}
        header_up X-Real-IP {remote}
        header_up X-Forwarded-For {remote}
        header_up X-Forwarded-Proto {scheme}
    }
}
EOF
```
Restart and verify Caddy:
```bash
systemctl restart caddy
systemctl status caddy
```

### Step 5. Configure Firewall Rules for Caddy
```bash
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
```

---

## Phase 3. Workflow Import & Automated Publication

### 3.1. Initialize Owner Credentials
Open `https://n8n.yourdomain.com` in your browser and complete the initial administrator registration.

### 3.2. Deploy Workflow Assets
Transfer your 6 production JSON workflow definitions to the VPS:
```bash
# From your local repository root:
scp -r workflows root@YOUR_SERVER_IP:/opt/n8n/
```

### 3.3. Import & Publish Workflows Inside the Container
Execute the following batch script on the server:
```bash
cd /opt/n8n

# Copy workflows into the container environment
docker cp workflows/01_Botify_Telegram_Main_Bot.json n8n:/tmp/01.json
docker cp workflows/02_Botify_Bitrix24_CRM_Lead_Sync.json n8n:/tmp/02.json
docker cp workflows/03_Botify_Telegram_Broadcast_Engine.json n8n:/tmp/03.json
docker cp workflows/04_Botify_Google_Sheets_Campaign_Engine.json n8n:/tmp/04.json
docker cp workflows/05_Botify_News_Broadcast_Engine.json n8n:/tmp/05.json
docker cp workflows/06_Botify_System_Error_Handler.json n8n:/tmp/06.json

# Import all 6 workflows
docker compose exec -u node n8n n8n import:workflow --input=/tmp/01.json
docker compose exec -u node n8n n8n import:workflow --input=/tmp/02.json
docker compose exec -u node n8n n8n import:workflow --input=/tmp/03.json
docker compose exec -u node n8n n8n import:workflow --input=/tmp/04.json
docker compose exec -u node n8n n8n import:workflow --input=/tmp/05.json
docker compose exec -u node n8n n8n import:workflow --input=/tmp/06.json

# Publish (activate) production workflows
docker compose exec -u node n8n n8n publish:workflow --id=8kkWBM3BynZtyY2q
docker compose exec -u node n8n n8n publish:workflow --id=7zLCTKZX4qkarIJs
docker compose exec -u node n8n n8n publish:workflow --id=Qbkk522Soe5TgXwH
docker compose exec -u node n8n n8n publish:workflow --id=a1WDdq5e4VzqsmEn
docker compose exec -u node n8n n8n publish:workflow --id=e7K9m2XqP8w4L1Nv
docker compose exec -u node n8n n8n publish:workflow --id=b071fyErr0rHand1r

# Restart n8n to refresh active webhook registrations
docker compose restart n8n
```

### 3.4. Link Credentials in the n8n UI
Navigate to **Credentials** in the n8n web interface:
1. **Telegram API Account:** Enter your production bot token from [@BotFather](https://t.me/BotFather).
2. **Google Gemini API Account:** Enter your Gemini API key (`gemini-3.8-flash` / `gemini-3.5-flash-lite`).

---

## Phase 4. System Monitoring & Resource Telemetry

Verify VPS resource consumption under active workload:
```bash
# 1. Inspect host memory and swap utilization
free -h
```
Standard telemetry output on a 1 GB RAM VPS:
```text
               total        used        free      shared  buff/cache   available
Mem:           961Mi       485Mi       180Mi       2.0Mi       296Mi       476Mi
Swap:          2.0Gi        45Mi       1.9Gi
```

```bash
# 2. Inspect Docker container metrics
docker stats --no-stream
```
Sample verified operational profile:
```text
CONTAINER ID   NAME      CPU %     MEM USAGE / LIMIT   MEM %     NET I/O
aff821428632   n8n       0.15%     380MiB / 750MiB     50.6%     12MB / 8MB
```

---

### 🏆 Architecture Comparison

| Metric / Requirement | Method 1: Cloudflare Tunnel | Method 2: DNS Proxy + Caddy |
| :--- | :---: | :---: |
| **Proxy Memory Footprint** | **~15–20 MB** | ~30–40 MB |
| **Exposed Inbound Ports** | **0 ports** (Outbound only) | 80, 443 |
| **Dynamic IP / CGNAT Compatibility** | **Yes** | No (Static IP required) |
| **Setup Complexity** | Single automated command | Caddyfile & DNS setup |
| **Recommendation for 1 GB RAM VPS** | ⭐ **Best Practice** | Robust Alternative |
