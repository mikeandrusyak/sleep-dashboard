# Sleep & Environment Dashboard

An interactive dashboard for sleep analysis — combines data from **Oura Ring**, **Apple Watch**, and **ThingSpeak** bedroom sensors.

## Data Sources
- **Oura Ring** — sleep score, sleep stages, HRV, heart rate (Oura API v2)
- **Apple Watch** — sleep duration, stages, HRV (via Health Auto Export)
- **ThingSpeak** — CO₂, temperature, humidity, light, sound, NO₂, VOC, CO

## Tech Stack
- **Python 3.12** + Plotly Dash + Flask
- **SQLite** (persistent storage)
- **APScheduler** — automatic data collection
- **Azure App Service (B1)** — hosting
- **FHNW GitLab CI/CD** — deployment

---

## Local Setup

```bash
# 1. Clone the repository
git clone <repo-url>
cd ivi

# 2. Create venv and install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Configure environment variables
cp .env.example .env
# Edit .env — add your API keys

# 4. Run
python app.py
# → http://localhost:8050
```

---

## Updating Data Manually

Data is collected automatically by the scheduler every ~30 minutes while the app is running.
To trigger a manual sync without restarting, run these one-liners:

```bash
source .venv/bin/activate

# Oura Ring (last 7 days)
python -c "from collector.oura import sync_oura; sync_oura(days_back=7)"

# ThingSpeak — last 60 min
python -c "from collector.thingspeak import sync_thingspeak; sync_thingspeak(minutes_back=60)"

# ThingSpeak — backfill last h
python -c "from collector.thingspeak import sync_thingspeak; sync_thingspeak(minutes_back=1440)"

# ThingSpeak — backfill last 7d
python -c "from collector.thingspeak import sync_thingspeak; sync_thingspeak(minutes_back=10080)"
```

Apple Watch data arrives automatically via the webhook (`POST /webhook/apple`) sent by **Health Auto Export** — no manual sync needed.

---

## Environment Variables (.env)

| Variable | Description |
|---|---|
| `OURA_TOKEN` | Oura Personal Access Token |
| `THINGSPEAK_CHANNEL_ID` | ThingSpeak channel ID |
| `THINGSPEAK_READ_KEY` | ThingSpeak Read API Key |
| `APPLE_WEBHOOK_SECRET` | Secret for Health Auto Export (optional) |
| `DB_PATH` | Path to SQLite database (default: `/home/data/sleep.db`) |

---

## Apple Watch Setup (Health Auto Export)

1. Install [Health Auto Export](https://apps.apple.com/app/id1115567069) on iPhone
2. Go to Settings → **Automation** → **REST API**
3. URL: `https://<your-app>.azurewebsites.net/webhook/apple`
4. Method: `POST`
5. Header: `X-Webhook-Secret: <your APPLE_WEBHOOK_SECRET>`

---

## Deploy to Azure App Service

### 1. Create App Service
```bash
az group create --name sleep-dashboard-rg --location westeurope
az appservice plan create --name sleep-plan --resource-group sleep-dashboard-rg --sku B1 --is-linux
az webapp create --name sleep-dashboard --resource-group sleep-dashboard-rg --plan sleep-plan --runtime "PYTHON:3.12"
```

### 2. Persistent storage for SQLite
```bash
az webapp config appsettings set --name sleep-dashboard --resource-group sleep-dashboard-rg --settings DB_PATH="/home/data/sleep.db"
```

### 3. Startup command in Azure Portal
```
bash startup.sh
```

### 4. GitLab CI/CD Variables (Settings → CI/CD → Variables)
| Variable | Value |
|---|---|
| `AZURE_CLIENT_ID` | Service Principal ID |
| `AZURE_CLIENT_SECRET` | Service Principal Secret |
| `AZURE_TENANT_ID` | Azure Tenant ID |
| `AZURE_RESOURCE_GROUP` | `sleep-dashboard-rg` |
| `AZURE_APP_NAME` | `sleep-dashboard` |
| `OURA_TOKEN` | Oura API token |
| `THINGSPEAK_CHANNEL_ID` | ThingSpeak channel ID |
| `THINGSPEAK_READ_KEY` | ThingSpeak read key |

---

## Project Structure

```
ivi/
├── app.py                    ← Entry point (Dash + Flask)
├── config.py                 ← Configuration
├── requirements.txt
├── startup.sh                ← Azure startup script
├── .gitlab-ci.yml            ← CI/CD pipeline
├── collector/
│   ├── oura.py               ← Oura API v2 client
│   ├── thingspeak.py         ← ThingSpeak client
│   └── scheduler.py          ← APScheduler (cron jobs)
├── webhook/
│   └── apple_health.py       ← Apple Watch webhook receiver
├── db/
│   └── models.py             ← SQLite schema + init
└── dashboard/
    ├── queries.py            ← Pandas/SQL query helpers
    ├── layout.py             ← Dash layout + date picker
    └── callbacks.py          ← Charts & interactivity
```
