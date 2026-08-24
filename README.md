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

---

## Static build (GitHub Pages)

The data set is frozen, so the dashboard can also be served as plain files —
no Python, no server — while keeping every interaction:

```bash
python build_static.py          # → docs/  (~7.5 MB)
python -m http.server -d docs 8000
```

`build_static.py` pre-renders every figure the user can reach with the same
builders the live app uses (`dashboard/figures.py`), and `docs/assets/app.js`
swaps between them client-side. Zoom, pan, hover, the user toggle and
click-a-bar-to-open-that-night all work unchanged; the timeline for each night
is fetched lazily (~160 KB) on first click.

Room sensor readings (logged every ~15 s) are downsampled to 1-minute bins on
export — averaged, except `sound`, which uses max so loud events survive.
Use `--resample none` for the raw resolution, or `--resample 2min` for a
smaller site.

The site has two tabs: **Dashboard** (the interactive charts) and **Report**
(`docs/report.html`), which embeds `IVI report.pdf` — dataset, preprocessing,
design rationale and the user evaluation. The PDF is copied to
`docs/ivi-report.pdf` by hand; re-copy it if the report changes.

To publish: push the repo to GitHub, then **Settings → Pages → Source: deploy
from branch → `main` / `/docs`**. Rerun `build_static.py` and commit `docs/`
whenever the data changes.
