"""Database query helpers for the dashboard."""
import pandas as pd
from db.models import get_connection

_OURA_PHASE = {"1": "Deep", "2": "Light", "3": "REM", "4": "Awake"}


def get_oura_phases(date: str) -> pd.DataFrame:
    """
    Decode Oura's sleep_phase_5_min string into a DataFrame of 5-minute intervals.
    Returns columns: start_time, end_time, stage, duration_sec.
    """
    conn = get_connection()
    row = conn.execute(
        "SELECT bedtime_start, sleep_phase_5_min FROM oura_sleep WHERE date = ?", (date,)
    ).fetchone()
    conn.close()

    if not row or not row["sleep_phase_5_min"] or not row["bedtime_start"]:
        return pd.DataFrame()

    start = pd.Timestamp(row["bedtime_start"])
    phases = row["sleep_phase_5_min"]
    records = []
    for i, code in enumerate(phases):
        seg_start = start + pd.Timedelta(minutes=i * 5)
        seg_end   = seg_start + pd.Timedelta(minutes=5)
        records.append({
            "start_time":   seg_start,
            "end_time":     seg_end,
            "stage":        _OURA_PHASE.get(code, "Light"),
            "duration_sec": 300,
        })
    return pd.DataFrame(records)


def get_oura_range(start: str | None = None, end: str | None = None) -> pd.DataFrame:
    """Return Oura sleep records for a date range, ordered by date."""
    conn = get_connection()
    where, params = _date_where("date", start, end)
    df = pd.read_sql_query(
        f"SELECT * FROM oura_sleep {where} ORDER BY date",
        conn, params=params,
    )
    conn.close()
    df["date"] = pd.to_datetime(df["date"])
    for col in ["total_sec", "deep_sec", "rem_sec", "light_sec", "awake_sec"]:
        df[col + "_h"] = df[col] / 3600
    return df


def get_apple_range(start: str | None = None, end: str | None = None) -> pd.DataFrame:
    """Return Apple sleep records for a date range, ordered by date."""
    conn = get_connection()
    where, params = _date_where("date", start, end)
    df = pd.read_sql_query(
        f"SELECT * FROM apple_sleep {where} ORDER BY date",
        conn, params=params,
    )
    conn.close()
    df["date"] = pd.to_datetime(df["date"])
    for col in ["total_sec", "deep_sec", "rem_sec", "light_sec", "awake_sec"]:
        df[col + "_h"] = df[col] / 3600
    return df


def get_oura_day(date: str) -> dict | None:
    """Return a single Oura sleep record as a dict, or None if not found."""
    conn = get_connection()
    cur = conn.execute("SELECT * FROM oura_sleep WHERE date = ?", (date,))
    row = cur.fetchone()
    conn.close()
    if row is None:
        return None
    return dict(row)


def get_apple_stages(date: str) -> pd.DataFrame:
    """Return Apple sleep stage segments for a given date as a DataFrame."""
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM apple_sleep_stages WHERE date = ? ORDER BY start_time",
        conn, params=(date,),
    )
    conn.close()
    if not df.empty:
        df["start_time"] = pd.to_datetime(df["start_time"], utc=True).dt.tz_convert("Europe/Zurich")
        df["end_time"] = pd.to_datetime(df["end_time"], utc=True).dt.tz_convert("Europe/Zurich")
        df["duration_min"] = df["duration_sec"] / 60
    return df


def get_room_night(date: str) -> pd.DataFrame:
    """
    Return room sensor readings for the sleep window of a given date.
    Sleep window = evening 20:00 of (date-1) through morning 10:00 of date.
    """
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT timestamp, co2, temperature, humidity, light, sound
        FROM room_sensors
        WHERE datetime(timestamp) >= date(?, '-1 day') || ' 20:00:00'
          AND datetime(timestamp) <= ? || ' 10:00:00'
        ORDER BY timestamp
        """,
        conn, params=(date, date),
    )
    conn.close()
    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df


def get_available_dates() -> list[str]:
    """Return sorted list of all dates that have at least one data source."""
    conn = get_connection()
    cur = conn.execute(
        "SELECT DISTINCT date FROM oura_sleep UNION SELECT DISTINCT date FROM apple_sleep ORDER BY date"
    )
    dates = [row[0] for row in cur.fetchall()]
    conn.close()
    return dates


def _date_where(col: str, start: str | None, end: str | None) -> tuple[str, list]:
    clauses, params = [], []
    if start:
        clauses.append(f"{col} >= ?")
        params.append(start)
    if end:
        clauses.append(f"{col} <= ?")
        params.append(end)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params
