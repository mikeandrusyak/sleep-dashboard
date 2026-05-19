"""Database query helpers for the dashboard."""
import pandas as pd
from data_access.models import get_connection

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

    # Merge consecutive same-stage 5-min slots into continuous blocks
    records = []
    block_start = start
    block_stage = _OURA_PHASE.get(phases[0], "Light")
    block_secs  = 300

    for i, code in enumerate(phases[1:], start=1):
        stage = _OURA_PHASE.get(code, "Light")
        if stage == block_stage:
            block_secs += 300
        else:
            records.append({
                "start_time":   block_start,
                "end_time":     block_start + pd.Timedelta(seconds=block_secs),
                "stage":        block_stage,
                "duration_sec": block_secs,
            })
            block_start = start + pd.Timedelta(minutes=i * 5)
            block_stage = stage
            block_secs  = 300

    records.append({
        "start_time":   block_start,
        "end_time":     block_start + pd.Timedelta(seconds=block_secs),
        "stage":        block_stage,
        "duration_sec": block_secs,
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


def get_apple_day(date: str) -> dict | None:
    """Return a single Apple sleep record as a dict, or None if not found."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM apple_sleep WHERE date = ?", (date,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_apple_stages(date: str) -> pd.DataFrame:
    """
    Return Apple sleep stage segments for the sleep session associated with *date*
    (i.e. the night that ends on *date* morning, matching Oura's convention).

    Filters by the Oura bedtime_start/bedtime_end window when available; falls back
    to a heuristic window of 20:00 previous evening → 12:00 noon of *date*.
    """
    conn = get_connection()

    # Try to get the Oura-defined sleep window for this date
    oura_row = conn.execute(
        "SELECT bedtime_start, bedtime_end FROM oura_sleep WHERE date = ?", (date,)
    ).fetchone()

    # Fetch stages from both the previous day and the current date
    prev_date = (pd.Timestamp(date) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    df = pd.read_sql_query(
        "SELECT * FROM apple_sleep_stages WHERE date IN (?, ?) ORDER BY start_time",
        conn, params=(prev_date, date),
    )
    conn.close()

    if df.empty:
        return df

    df["start_time"] = pd.to_datetime(df["start_time"], format="mixed", utc=True)
    df["end_time"]   = pd.to_datetime(df["end_time"], format="mixed", utc=True)

    # Determine the sleep window in UTC
    if oura_row and oura_row["bedtime_start"] and oura_row["bedtime_end"]:
        window_start = pd.Timestamp(oura_row["bedtime_start"]).tz_convert("UTC")
        window_end   = pd.Timestamp(oura_row["bedtime_end"]).tz_convert("UTC")
    else:
        tz = "Europe/Zurich"
        window_start = pd.Timestamp(f"{prev_date}T20:00:00").tz_localize(tz).tz_convert("UTC")
        window_end   = pd.Timestamp(f"{date}T12:00:00").tz_localize(tz).tz_convert("UTC")

    df = df[(df["start_time"] >= window_start) & (df["start_time"] < window_end)].copy()

    if not df.empty:
        tz = "Europe/Zurich"
        df["start_time"] = df["start_time"].dt.tz_convert(tz)
        df["end_time"]   = df["end_time"].dt.tz_convert(tz)
        df["duration_min"] = df["duration_sec"] / 60

    return df


def get_room_night(date: str) -> pd.DataFrame:
    """
    Return room sensor readings for the sleep window of a given date.
    Sleep window = evening 20:00 UTC of (date-1) through 13:00 UTC of date.
    """
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT timestamp, co2, temperature, humidity, light, sound
        FROM room_sensors
        WHERE datetime(timestamp) >= date(?, '-1 day') || ' 20:00:00'
          AND datetime(timestamp) <= ? || ' 13:00:00'
        ORDER BY timestamp
        """,
        conn, params=(date, date),
    )
    conn.close()
    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df


def get_db_date_range(user: str = "mykhailo") -> tuple[str, str]:
    """Return (start_date, end_date) for the last 30 days of data stored in DB."""
    table = "oura_sleep" if user == "mykhailo" else "apple_sleep"
    conn = get_connection()
    row = conn.execute(f"SELECT MAX(date) FROM {table}").fetchone()
    conn.close()
    max_date_str = row[0] if row and row[0] else pd.Timestamp.now().strftime("%Y-%m-%d")
    max_date = pd.Timestamp(max_date_str)
    start_date = (max_date - pd.Timedelta(days=30)).strftime("%Y-%m-%d")
    return start_date, max_date_str


def get_available_dates() -> list[str]:
    """Return sorted list of all dates that have at least one data source."""
    conn = get_connection()
    cur = conn.execute(
        "SELECT DISTINCT date FROM oura_sleep UNION SELECT DISTINCT date FROM apple_sleep ORDER BY date"
    )
    dates = [row[0] for row in cur.fetchall()]
    conn.close()
    return dates


def get_correlations(user: str = "mykhailo") -> pd.DataFrame:
    """Return aggregated data for correlation analysis (room avg vs sleep metrics)."""
    conn = get_connection()
    table = "oura_sleep" if user == "mykhailo" else "apple_sleep"
    
    if user == "mykhailo":
        score_col = "s.score,"
        eff_col = "s.efficiency,"
    else:
        score_col = "NULL as score,"
        # Apple Health doesn't have a single 'efficiency' column in our schema
        eff_col = "NULL as efficiency,"

    query = f"""
    WITH nightly_room AS (
        SELECT
            -- If time is after 12:00, it's the evening of the 'previous' day for the sleep record
            -- If time is before 12:00, it's the morning of the 'current' sleep record date
            CASE 
                WHEN time(timestamp, 'localtime') >= '12:00:00' THEN date(timestamp, 'localtime', '+1 day')
                ELSE date(timestamp, 'localtime')
            END as sleep_date,
            avg(co2)         as avg_co2,
            avg(temperature) as avg_temp,
            avg(humidity)    as avg_humidity,
            avg(sound)       as avg_sound
        FROM room_sensors
        WHERE time(timestamp, 'localtime') >= '22:00:00'
           OR time(timestamp, 'localtime') <= '08:00:00'
        GROUP BY sleep_date
    )
    SELECT
        s.date,
        {score_col}
        s.total_sec,
        s.deep_sec,
        s.rem_sec,
        {eff_col}
        s.hrv_avg,
        r.avg_co2,
        r.avg_temp,
        r.avg_humidity,
        r.avg_sound
    FROM {table} s
    JOIN nightly_room r ON s.date = r.sleep_date
    ORDER BY s.date
    """
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df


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
