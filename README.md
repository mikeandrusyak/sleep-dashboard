# Sleep & Environment Dashboard

An interactive dashboard for sleep analysis — combines data from **Oura Ring**, **Apple Watch**, and **ThingSpeak** bedroom sensors.

Two user profiles are available via a toggle in the navbar: **Mykhailo (Oura Ring)** and **Kateryna (Apple Watch)**.

## Quick Start

```bash
git clone <repo-url>
cd ivi

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python app.py
# → http://localhost:8050
```

If no local database is found, the app automatically downloads a pre-collected backup from Google Drive.

---

## Screenshots

| Main Overview | Detailed Analysis | Room Sensors |
|---|---|---|
| ![Main](screenshots/main_overview.png) | ![Detailed](screenshots/detailed_analisys.png) | ![Sensors](screenshots/sensors.png) |

## Data Sources

- **Oura Ring** — sleep score, sleep stages, HRV, heart rate, respiratory rate (Oura API v2)
- **Apple Watch** — sleep duration, stages, HRV, respiratory rate (via Health Auto Export)
- **ThingSpeak** — CO₂, temperature, humidity, light, sound, NO₂, VOC, CO

## Tech Stack

- **Python 3.14** + Plotly Dash + Flask
- **SQLite** (persistent storage)
- **Google Drive** — automatic DB restore via `gdown` on first launch

---

## Project Structure

```
ivi/
├── app.py                    ← Entry point (Dash + Flask)
├── config.py                 ← Configuration
├── requirements.txt
├── collector/
│   ├── oura.py               ← Oura API v2 client
│   ├── thingspeak.py         ← ThingSpeak client
│   └── scheduler.py          ← APScheduler (cron jobs)
├── webhook/
│   └── apple_health.py       ← Apple Watch webhook receiver
├── data_access/
│   ├── models.py             ← SQLite schema + init + migrations
│   ├── queries.py            ← Shared query helpers
│   └── restore.py            ← Google Drive DB restore on startup
└── dashboard/
    ├── queries.py            ← Pandas/SQL query helpers
    ├── layout.py             ← Dash layout + user toggle + date picker
    └── callbacks.py          ← Charts & interactivity
```
