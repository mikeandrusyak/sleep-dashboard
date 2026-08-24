#!/usr/bin/env python3
"""Build a fully static, still-interactive version of the dashboard into ./docs.

The live app is Plotly Dash, so every interaction is a round-trip to Flask+SQLite.
The data set is frozen, so instead we pre-render every figure the user can reach
and let a small JS front-end swap between them client-side. The result is plain
files that GitHub Pages can serve.

    python build_static.py            # → docs/
    python build_static.py --resample 2min --out site

Room sensor readings are logged every ~15 s (~4000 points per night). They are
downsampled before export — see ``dashboard.figures._resample_room``.
"""
import argparse
import json
import shutil
from html import escape
from pathlib import Path

import plotly.io as pio

from data_access.models import init_db
from data_access.restore import restore_if_empty
from config import DB_PATH
from dashboard.figures import build_corr_heatmap, build_night, build_overview, overview_dates

USERS = {
    "mykhailo": "Mykhailo (Oura)",
    "kateryna": "Kateryna (Apple)",
}

ROOT = Path(__file__).parent


def fig_json(fig) -> dict:
    """Serialise a figure the way Plotly itself would (handles pandas/numpy)."""
    return json.loads(pio.to_json(fig))


def badges_html(badge_rows: list[list[dict]]) -> str:
    """Render the badge spec as Bootstrap 5 markup (mirrors the Dash version)."""
    rows = [r for r in badge_rows if r]
    if not rows:
        return ""

    margins = ["mb-1", "mb-1", ""]
    out = []
    for i, row in enumerate(badge_rows):
        spans = "".join(
            f'<span class="badge text-bg-{escape(b["color"])} me-1" '
            f'title="{escape(b["title"])}">{escape(b["text"])}</span>'
            for b in row
        )
        out.append(
            f'<div class="d-flex justify-content-end flex-wrap {margins[i]}">{spans}</div>'
        )
    return "".join(out)


def build(out_dir: Path, resample: str | None) -> None:
    data_dir = out_dir / "data"
    nights_dir = data_dir / "nights"
    if nights_dir.exists():
        shutil.rmtree(nights_dir)
    nights_dir.mkdir(parents=True, exist_ok=True)

    manifest = {"users": {}}

    for user, label in USERS.items():
        print(f"\n── {user} ──")
        fig, avg_duration, avg_hr, score_val, score_label, title = build_overview(user, None)
        dates = overview_dates(user)

        manifest["users"][user] = {
            "label": label,
            "title": title,
            "stats": {
                "avgDuration": avg_duration,
                "avgHr": avg_hr,
                "scoreValue": score_val,
                "scoreLabel": score_label,
            },
            "dates": dates,
            "overview": fig_json(fig),
            "heatmap": fig_json(build_corr_heatmap(user)),
        }

        user_dir = nights_dir / user
        user_dir.mkdir(parents=True, exist_ok=True)

        total_kb = 0
        for date in dates:
            night_fig, night_title, badge_rows = build_night(date, user, room_resample=resample)
            payload = {
                "figure": fig_json(night_fig),
                "title": night_title,
                "badges": badges_html(badge_rows),
            }
            target = user_dir / f"{date}.json"
            target.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
            kb = target.stat().st_size / 1024
            total_kb += kb
            print(f"  {date}  {kb:7.1f} KB")
        print(f"  → {len(dates)} nights, {total_kb/1024:.1f} MB")

    manifest_path = data_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, separators=(",", ":")), encoding="utf-8")
    print(f"\nmanifest.json  {manifest_path.stat().st_size/1024:.1f} KB")

    total = sum(f.stat().st_size for f in out_dir.rglob("*") if f.is_file())
    print(f"Total site size: {total/1024/1024:.1f} MB → {out_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="docs", help="output directory (default: docs)")
    parser.add_argument("--resample", default="1min",
                        help="room sensor downsampling interval, or 'none' (default: 1min)")
    args = parser.parse_args()

    restore_if_empty(DB_PATH)
    init_db()

    resample = None if args.resample.lower() == "none" else args.resample
    build(ROOT / args.out, resample)


if __name__ == "__main__":
    main()
