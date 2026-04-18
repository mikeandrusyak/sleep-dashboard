from flask import Blueprint, jsonify, request
from dashboard.queries import (
    get_oura_range, get_apple_range, get_oura_phases, get_apple_stages, get_room_night,
    get_available_dates, get_oura_day, get_apple_day
)
import pandas as pd
from db.models import get_connection

api_bp = Blueprint("api", __name__)

@api_bp.route("/api/sleep/summary")
def sleep_summary():
    """Return daily summary for the calendar heatmap."""
    user = request.args.get("user", "mykhailo")
    start = request.args.get("start")
    end = request.args.get("end")
    
    if user == "mykhailo":
        df = get_oura_range(start, end)
        if df.empty: return jsonify([])
        result = df[["date", "score", "total_sec"]].copy()
    else:
        df = get_apple_range(start, end)
        if df.empty: return jsonify([])
        result = df[["date", "total_sec"]].copy()
        result["score"] = None
        
    result["date"] = result["date"].dt.strftime("%Y-%m-%d")
    return jsonify(result.to_dict(orient="records"))

@api_bp.route("/api/sleep/night/<date>")
def night_detail(date):
    """Return detailed sleep phases and room sensors for a night."""
    user = request.args.get("user", "mykhailo")
    room_data = get_room_night(date)
    
    if user == "mykhailo":
        phases = get_oura_phases(date)
        summary = get_oura_day(date)
    else:
        phases = get_apple_stages(date)
        summary = get_apple_day(date)
    
    # Format for JSON
    def format_df(df):
        if df.empty or isinstance(df, list): return []
        df = df.copy()
        for col in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[col]):
                df[col] = df[col].dt.strftime("%Y-%m-%dT%H:%M:%S")
        return df.to_dict(orient="records")

    return jsonify({
        "date": date,
        "user": user,
        "stages": format_df(phases),
        "room": format_df(room_data),
        "summary": summary
    })

@api_bp.route("/api/correlations")
def correlations():
    """Return aggregated data for scatter plots (Room avg vs Sleep score)."""
    user = request.args.get("user", "mykhailo")
    conn = get_connection()
    table = "oura_sleep" if user == "mykhailo" else "apple_sleep"
    score_col = "s.score," if user == "mykhailo" else "NULL as score,"
    
    query = f"""
    WITH nightly_room AS (
        SELECT 
            date(timestamp, 'localtime') as day,
            avg(co2) as avg_co2,
            avg(temperature) as avg_temp,
            avg(humidity) as avg_humidity
        FROM room_sensors
        WHERE time(timestamp, 'localtime') >= '22:00:00' 
           OR time(timestamp, 'localtime') <= '08:00:00'
        GROUP BY day
    )
    SELECT 
        s.date,
        {score_col}
        s.total_sec,
        s.deep_sec,
        r.avg_co2,
        r.avg_temp,
        r.avg_humidity
    FROM {table} s
    JOIN nightly_room r ON s.date = r.day
    ORDER BY s.date
    """
    df = pd.read_sql_query(query, conn)
    conn.close()
    return jsonify(df.to_dict(orient="records"))

@api_bp.route("/api/dates")
def available_dates():
    return jsonify(get_available_dates())
