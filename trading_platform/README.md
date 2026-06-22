# Intraday Paper Trading Platform

A production-grade modular intraday paper trading platform for Indian equity markets using Angel One SmartAPI. Runs on Python 3.12+, optimized for 1 GB RAM on AWS Ubuntu.

## Features

- Automated stock selection (20-40 stocks from NIFTY 100 / F&O universe)
- WebSocket live market data feed with auto-reconnect
- 1-minute and 5-minute candle building (no raw tick storage)
- Indicators: Session VWAP, Anchored VWAP, Synthetic CVD, RVOL, ATR, Opening Range
- Market regime classification: trend / range / volatile / weak
- Sector strength tracking (BANKNIFTY, IT, AUTO, PHARMA, FMCG, METAL, ENERGY)
- Three strategies: Trend Continuation, Opening Range Breakout, Mean Reversion
- Trade quality scoring (min score 3/7 required)
- Risk management: daily drawdown limit, per-trade risk, cooldown, adaptive sizing
- Paper execution engine with slippage simulation
- Full Indian charge calculation (brokerage, STT, GST, SEBI, stamp duty)
- Force square-off at 15:25 IST (independent watchdog thread)
- Flask web dashboard with AJAX polling
- End-of-day HTML report generation
- Rotating log files

---

## Local Development Setup

### 1. Clone and enter the project

```bash
git clone <repo-url>
cd trading-platform
```

### 2. Create a virtual environment

```bash
python3.12 -m venv venv
source venv/bin/activate   # Linux/Mac
venv\Scripts\activate      # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure credentials

```bash
cp .env.example .env
# Edit .env and fill in your Angel One SmartAPI credentials
```

### 5. Run the platform

```bash
python main.py
```

Dashboard opens at: http://localhost:5000

---

## AWS Free Tier Deployment Guide

### Step 1: AWS Account and EC2

1. Create an AWS account at https://aws.amazon.com
2. Go to EC2 → Launch Instance
3. Choose: Ubuntu Server 22.04 LTS (Free Tier eligible)
4. Instance type: t2.micro (1 vCPU, 1 GB RAM)
5. Storage: 20 GB gp2
6. Security Group: Allow inbound TCP 22 (SSH) and TCP 5000 (dashboard)
7. Create or select a key pair and download the .pem file
8. Launch the instance

### Step 2: Connect via SSH

```bash
chmod 400 your-key.pem
ssh -i your-key.pem ubuntu@<your-ec2-public-ip>
```

### Step 3: System Setup

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3.12 python3.12-venv python3-pip git sqlite3 build-essential
```

### Step 4: Create a Swap File (critical for 1 GB RAM)

```bash
sudo fallocate -l 1G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

### Step 5: Deploy the Code

```bash
git clone <your-repo-url> /home/ubuntu/trading-platform
cd /home/ubuntu/trading-platform
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env   # Fill in your credentials
```

### Step 6: Create a systemd Service

```bash
sudo nano /etc/systemd/system/trading.service
```

Paste:

```ini
[Unit]
Description=Paper Trading Platform
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/trading-platform
Environment=PATH=/home/ubuntu/trading-platform/venv/bin
ExecStart=/home/ubuntu/trading-platform/venv/bin/python main.py
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable trading
sudo systemctl start trading
sudo systemctl status trading
```

### Step 7: Disable Unnecessary Services (memory optimization)

```bash
sudo systemctl disable snapd
sudo systemctl disable multipathd
sudo systemctl stop snapd
```

---

## DuckDNS Setup

### 1. Get a Free Domain

1. Go to https://www.duckdns.org
2. Sign in with Google/GitHub
3. Create a subdomain: e.g., `mytrader.duckdns.org`
4. Note your token

### 2. Install DuckDNS Auto-Updater on Server

```bash
mkdir ~/duckdns && cd ~/duckdns
nano duck.sh
```

Paste (replace TOKEN and DOMAIN):

```bash
#!/bin/bash
echo url="https://www.duckdns.org/update?domains=YOURDOMAIN&token=YOURTOKEN&ip=" | curl -k -o ~/duckdns/duck.log -K -
```

```bash
chmod 700 duck.sh
./duck.sh   # Test it
cat duck.log  # Should show "OK"
```

### 3. Set Up Cron Job

```bash
crontab -e
```

Add:

```
*/5 * * * * ~/duckdns/duck.sh >/dev/null 2>&1
```

### 4. Access Dashboard

Open your browser: `http://mytrader.duckdns.org:5000`

---

## Optional HTTPS with Nginx + Certbot

### Install Nginx

```bash
sudo apt install -y nginx certbot python3-certbot-nginx
```

### Configure Nginx Proxy

```bash
sudo nano /etc/nginx/sites-available/trading
```

Paste:

```nginx
server {
    listen 80;
    server_name mytrader.duckdns.org;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/trading /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### Get SSL Certificate

```bash
sudo certbot --nginx -d mytrader.duckdns.org
```

### Auto-renewal

```bash
sudo crontab -e
```

Add:

```
0 12 * * * /usr/bin/certbot renew --quiet
```

---

## Operations

### Start / Stop / Restart

```bash
sudo systemctl start trading
sudo systemctl stop trading
sudo systemctl restart trading
```

### Check Logs

```bash
sudo journalctl -u trading -f           # Live service logs
tail -f /home/ubuntu/trading-platform/logs/platform.log
tail -f /home/ubuntu/trading-platform/logs/errors.log
```

### Monitor Memory

```bash
free -h
top -u ubuntu
```

### Monitor Health

Open the dashboard → Health tab.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Login fails | Check API_KEY, CLIENT_ID, PIN, TOTP_SECRET in .env |
| WebSocket disconnects constantly | Check internet; TOTP may have expired; re-login |
| Memory > 800 MB | Reduce MAX_WATCHLIST_SIZE; check for log file growth |
| No signals firing | Check MIN_TRADE_SCORE; check RVOL threshold; wait for signal window (09:20-14:45) |
| Database locked error | Only one process should run at a time; check for zombie processes |
| Flask port 5000 in use | Change PORT in .env or kill the occupying process |

---

## Backup Strategy

```bash
# Daily backup of DB and reports
cp /home/ubuntu/trading-platform/data/trading.db ~/backups/trading_$(date +%Y%m%d).db
cp -r /home/ubuntu/trading-platform/reports ~/backups/reports_$(date +%Y%m%d)/
```

Add to crontab for automation:
```
0 16 * * 1-5 cp /home/ubuntu/trading-platform/data/trading.db ~/backups/trading_$(date +\%Y\%m\%d).db
```

---

## Git Workflow

```bash
git init
git add .
git commit -m "Initial platform setup"

# Daily workflow
git add -A
git commit -m "Trading session YYYY-MM-DD"

# Rollback
git log --oneline
git checkout <commit-sha> -- <file>
```

---

## RAM Optimization Summary

- Raw ticks are never stored; only completed candles persist
- All indicator buffers use `deque(maxlen=N)` (fixed memory)
- No pandas DataFrames in the live trading path
- `gc.collect()` runs every 30 minutes via APScheduler
- SQLite WAL mode reduces write contention
- Flask runs with 1 worker thread (no gunicorn workers needed for paper trading)
- Swap file provides overflow protection on 1 GB RAM systems
