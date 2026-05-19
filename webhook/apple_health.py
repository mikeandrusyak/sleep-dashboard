import hashlib
import hmac
import logging
from datetime import datetime
from flask import Blueprint, request, jsonify
from data_access.models import get_connection
from config import APPLE_WEBHOOK_SECRET

logger = logging.getLogger(__name__)
apple_bp = Blueprint("apple", __name__)


def _verify_secret(req) -> bool:
    """Optional HMAC verification if APPLE_WEBHOOK_SECRET is set."""
    if not APPLE_WEBHOOK_SECRET:
        return True
    sig = req.headers.get("X-Webhook-Secret", "")
    return hmac.compare_digest(sig, APPLE_WEBHOOK_SECRET)


def _parse_duration(metrics: list, metric_name: str) -> int | None:
    for m in metrics:
        if m.get("name") == metric_name:
            data = m.get("data", [])
            if data:
                return int(sum(d.get("qty", 0) for d in data) * 60)
    return None


def _parse_avg(metrics: list, metric_name: str) -> float | None:
    for m in metrics:
        if m.get("name") == metric_name:
            data = m.get("data", [])
            vals = [d.get("avg", d.get("qty")) for d in data if d.get("avg") or d.get("qty")]
            if vals:
                return round(sum(vals) / len(vals), 1)
    return None


@apple_bp.route("/webhook/apple", methods=["POST"])
def receive_apple_health():
    if not _verify_secret(request):
        return jsonify({"error": "unauthorized"}), 401

    payload = request.get_json(silent=True)
    if not payload:
        return jsonify({"error": "invalid JSON"}), 400

    logger.info("Apple payload keys: %s", list(payload.keys()))
    data = payload.get("data", {})
    metrics = data.get("metrics", [])
    logger.info("Metrics received: %s", [m.get("name") for m in metrics])
    # DEBUG: log full payload to see exact structure
    import json
    logger.info("FULL PAYLOAD: %s", json.dumps(payload, indent=2)[:3000])

    # Group sleep data by date + collect individual stage intervals
    sleep_by_date: dict[str, dict] = {}
    stage_intervals: list[dict] = []

    STAGE_MAP = {
        "deep": "Deep",
        "rem": "REM",
        "core": "Light",
        "light": "Light",
        "awake": "Awake",
        "in bed": "In Bed",
        "asleep": "In Bed",
    }

    for m in metrics:
        name = m.get("name", "")
        for entry in m.get("data", []):
            d = entry.get("date", entry.get("startDate", ""))[:10]
            if not d:
                continue
            if d not in sleep_by_date:
                sleep_by_date[d] = {}

            if name == "sleep_analysis":
                qty = int(entry.get("qty", 0) * 3600)
                val_name = entry.get("value", "").lower()
                start_time = entry.get("startDate", entry.get("start", ""))
                end_time = entry.get("endDate", entry.get("end", ""))

                # Determine stage label
                stage_label = None
                for key, label in STAGE_MAP.items():
                    if key in val_name:
                        stage_label = label
                        break

                # Save individual interval for hypnogram
                if stage_label and stage_label != "In Bed" and start_time and end_time:
                    stage_intervals.append({
                        "date": d,
                        "start_time": start_time,
                        "end_time": end_time,
                        "stage": stage_label,
                        "duration_sec": qty,
                    })

                # Aggregate daily totals
                if "in bed" in val_name or "asleep" in val_name:
                    sleep_by_date[d]["total_sec"] = sleep_by_date[d].get("total_sec", 0) + qty
                elif "deep" in val_name:
                    sleep_by_date[d]["deep_sec"] = sleep_by_date[d].get("deep_sec", 0) + qty
                elif "rem" in val_name:
                    sleep_by_date[d]["rem_sec"] = sleep_by_date[d].get("rem_sec", 0) + qty
                elif "core" in val_name or "light" in val_name:
                    sleep_by_date[d]["light_sec"] = sleep_by_date[d].get("light_sec", 0) + qty
                elif "awake" in val_name:
                    sleep_by_date[d]["awake_sec"] = sleep_by_date[d].get("awake_sec", 0) + qty

            elif name == "heart_rate" and entry.get("Avg"):
                sleep_by_date[d]["hr_avg"] = float(entry["Avg"])

            elif name == "heart_rate_variability":
                qty = entry.get("qty")
                if qty:
                    sleep_by_date[d]["hrv_avg"] = float(qty)

            elif name == "respiratory_rate":
                qty = entry.get("qty") or entry.get("avg")
                if qty:
                    prev = sleep_by_date[d].get("_breath_sum", 0)
                    count = sleep_by_date[d].get("_breath_count", 0)
                    sleep_by_date[d]["_breath_sum"] = prev + float(qty)
                    sleep_by_date[d]["_breath_count"] = count + 1

    conn = get_connection()
    inserted = 0
    with conn:
        for day, vals in sleep_by_date.items():
            # Calculate total from phases if "In Bed" wasn't in payload
            if not vals.get("total_sec"):
                vals["total_sec"] = (
                    vals.get("deep_sec", 0) +
                    vals.get("rem_sec", 0) +
                    vals.get("light_sec", 0) +
                    vals.get("awake_sec", 0)
                )
            if not vals.get("total_sec"):
                continue
            # Compute average breathing rate from accumulated samples
            breath_avg = None
            if vals.get("_breath_count"):
                breath_avg = round(vals["_breath_sum"] / vals["_breath_count"], 1)
            row_id = f"apple_{day}"
            conn.execute("""
                INSERT OR REPLACE INTO apple_sleep
                    (id, date, total_sec, deep_sec, rem_sec, light_sec, awake_sec, hr_avg, hrv_avg, breath_avg)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                row_id, day,
                vals.get("total_sec"),
                vals.get("deep_sec"),
                vals.get("rem_sec"),
                vals.get("light_sec"),
                vals.get("awake_sec"),
                vals.get("hr_avg"),
                vals.get("hrv_avg"),
                breath_avg,
            ))
            inserted += 1

        # Save individual sleep stage intervals for hypnogram
        stages_inserted = 0
        for s in stage_intervals:
            conn.execute("""
                INSERT OR IGNORE INTO apple_sleep_stages
                    (date, start_time, end_time, stage, duration_sec)
                VALUES (?, ?, ?, ?, ?)
            """, (s["date"], s["start_time"], s["end_time"], s["stage"], s["duration_sec"]))
            stages_inserted += 1

        conn.execute(
            "INSERT INTO sync_log (source, status, message) VALUES (?, ?, ?)",
            ("apple_watch", "ok", f"Inserted/updated {inserted} daily records, {stages_inserted} stage intervals")
        )
    conn.close()

    logger.info("Apple Health webhook: saved %d sleep records", inserted)
    return jsonify({"status": "ok", "saved": inserted}), 200
