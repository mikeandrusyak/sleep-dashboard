import pandas as pd
from data_access.models import get_connection


def get_oura_sleep(start_date: str, end_date: str) -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM oura_sleep WHERE date BETWEEN ? AND ? ORDER BY date",
        conn, params=(start_date, end_date)
    )
    conn.close()
    return df


def get_apple_sleep(start_date: str, end_date: str) -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM apple_sleep WHERE date BETWEEN ? AND ? ORDER BY date",
        conn, params=(start_date, end_date)
    )
    conn.close()
    return df


def get_room_sensors(start_ts: str, end_ts: str) -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM room_sensors WHERE timestamp BETWEEN ? AND ? ORDER BY timestamp",
        conn, params=(start_ts, end_ts)
    )
    conn.close()
    return df


def get_date_range():
    conn = get_connection()
    cur = conn.execute("""
        SELECT MIN(date) as min_date, MAX(date) as max_date FROM (
            SELECT date FROM oura_sleep
            UNION ALL
            SELECT date FROM apple_sleep
        )
    """)
    row = cur.fetchone()
    conn.close()
    return row["min_date"], row["max_date"]
