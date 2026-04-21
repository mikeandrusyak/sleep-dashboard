"""Dash callbacks — all interactivity for the Sleep Dashboard."""
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import dash_bootstrap_components as dbc
from dash import Input, Output, html, no_update, callback
from datetime import datetime, timedelta
from dashboard.queries import (
    get_apple_stages,
    get_apple_range,
    get_apple_day,
    get_oura_day,
    get_oura_range,
    get_oura_phases,
    get_room_night,
    get_correlations
)
from dashboard.layout import STAGE_COLORS, OURA_COLOR, APPLE_COLOR

# ── Helpers ──────────────────────────────────────────────────────────────────

def _empty_fig(msg: str = "No data") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=msg, xref="paper", yref="paper", x=0.5, y=0.5,
                       showarrow=False, font=dict(size=14, color="#aaa"))
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      xaxis=dict(visible=False), yaxis=dict(visible=False), margin=dict(l=0,r=0,t=0,b=0))
    return fig

def _base_layout(**kwargs) -> dict:
    return dict(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, system-ui, sans-serif", size=11),
        **kwargs,
    )

def register_callbacks(app):

    # 1. Update 30-Day Overview & Monthly Stats (with bar highlighting)
    @app.callback(
        Output("chart-monthly-bars", "figure"),
        Output("stat-avg-duration", "children"),
        Output("stat-avg-hr", "children"),
        Output("stat-avg-score", "children"),
        Output("stat-score-label", "children"),
        Output("overview-title", "children"),
        Input("user-toggle", "value"),
        Input("selected-date-store", "data"),
    )
    def update_overview(user, date_str):
        from dash import ctx
        # Clear selection when user switches
        if ctx.triggered_id == "user-toggle":
            date_str = None

        end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")

        if user == "mykhailo":
            df = get_oura_range(start_date, end_date)
            title = "30-Day Sleep Duration (Oura)"
            score_label = "Avg Oura Score"
        else:
            df = get_apple_range(start_date, end_date)
            title = "30-Day Sleep Duration (Apple Health)"
            score_label = "Days with Data"

        if df.empty:
            return _empty_fig("No data for the last 30 days"), "--", "--", "--", score_label, title

        def get_color(h):
            if h < 5: return "#d73027"
            if h < 6: return "#f46d43"
            if h < 7: return "#fdae61"
            if h < 8: return "#a6d96a"
            return "#1a9850"

        selected = pd.Timestamp(date_str).date() if date_str else None
        dates = pd.to_datetime(df["date"]).dt.date
        opacities = [1.0 if (selected is None or d == selected) else 0.3 for d in dates]
        line_widths = [2 if (selected is not None and d == selected) else 0 for d in dates]

        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=df["date"],
            y=df["total_sec_h"],
            marker_color=[get_color(h) for h in df["total_sec_h"]],
            marker_opacity=opacities,
            marker_line_color="#333",
            marker_line_width=line_widths,
            hovertemplate="<b>%{x|%a, %d %b}</b><br>Duration: %{y:.1f}h<extra></extra>",
        ))

        fig.update_layout(
            **_base_layout(margin=dict(l=40, r=10, t=10, b=40)),
            xaxis=dict(tickformat="%d %b", gridcolor="#f5f5f5", dtick="D1"),
            yaxis=dict(title="Hours", gridcolor="#f5f5f5", zeroline=False),
            clickmode="event",
        )

        avg_duration = df["total_sec_h"].mean()
        avg_hr = df["hr_avg"].dropna().mean() if "hr_avg" in df.columns else 0

        if user == "mykhailo":
            avg_score = df["score"].dropna().mean()
            score_val = f"{avg_score:.0f}" if not pd.isna(avg_score) else "--"
        else:
            score_val = str(len(df))

        return fig, f"{avg_duration:.1f}h", f"{avg_hr:.0f} bpm" if avg_hr > 0 else "--", score_val, score_label, title

    # 2. Capture clicked date
    @app.callback(
        Output("selected-date-store", "data"),
        Input("chart-monthly-bars", "clickData"),
    )
    def capture_click(click_data):
        if not click_data:
            return no_update
        return click_data["points"][0]["x"]

    # 3. Update Nightly Detail Synchronized Timeline
    @app.callback(
        Output("chart-nightly-detail", "figure"),
        Output("detail-title", "children"),
        Output("night-badges", "children"),
        Input("selected-date-store", "data"),
        Input("user-toggle", "value"),
    )
    def update_night_detail(date_str, user):
        if not date_str:
            return _empty_fig("Click a bar above to see night details"), "Nightly Timeline", []

        # Fetch data
        if user == "mykhailo":
            stages_df = get_oura_phases(date_str)
            summary = get_oura_day(date_str)
        else:
            stages_df = get_apple_stages(date_str)
            summary = get_apple_day(date_str)
        
        room_df = get_room_night(date_str)
        
        if stages_df.empty:
            return _empty_fig(f"No sleep data for {date_str}"), f"Timeline: {date_str}", []

        # Subplots configuration (D3 Style: Synchronized Tracks)
        has_room = not room_df.empty
        n_rows = 4 if has_room else 1
        row_heights = [0.4, 0.2, 0.2, 0.2] if has_room else [1.0]
        
        fig = make_subplots(
            rows=n_rows, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.04,
            row_heights=row_heights,
            subplot_titles=["Sleep Phases", "CO2 (ppm)", "Temperature (°C)", "Humidity (%)"] if has_room else ["Sleep Phases"]
        )

        # Track 1: Hypnogram (Stages)
        _LEVELS = {"Deep": 1, "Light": 2, "REM": 3, "Awake": 4}
        for stage, color in STAGE_COLORS.items():
            subset = stages_df[stages_df["stage"] == stage]
            if subset.empty: continue
            
            # Draw as horizontal bars (blocks)
            mid = subset["start_time"] + pd.to_timedelta(subset["duration_sec"] / 2, unit="s")
            fig.add_trace(go.Bar(
                name=stage,
                x=mid,
                y=[_LEVELS.get(stage, 1)] * len(subset),
                width=subset["duration_sec"].values * 1000,
                marker_color=color,
                marker_line_width=0,
                hovertemplate=f"<b>{stage}</b><br>%{{x|%H:%M}} (%{{customdata}}m)<extra></extra>",
                customdata=(subset["duration_sec"]/60).astype(int),
                legendgroup="stages"
            ), row=1, col=1)

        fig.update_yaxes(
            tickmode="array",
            tickvals=[1, 2, 3, 4],
            ticktext=["Deep", "Light", "REM", "Awake"],
            range=[0.5, 4.5],
            gridcolor="#f0f0f0",
            row=1, col=1
        )

        # Track 2-4: Room Sensors
        if has_room:
            # CO2 Track — colored by air quality zones
            _co2_zone_colors = {
                "blue":  ("#4A90D9", "rgba(74,144,217,0.12)"),   # < 650 ppm
                "green": ("#27AE60", "rgba(39,174,96,0.12)"),    # 650–1000 ppm
                "red":   ("#E74C3C", "rgba(231,76,60,0.12)"),    # > 1000 ppm
            }
            def _co2_zone(v):
                return "blue" if v < 650 else ("green" if v < 1000 else "red")

            _ts = list(room_df["timestamp"])
            _co2 = list(room_df["co2"])
            _seen_zones: set = set()
            _i = 0
            while _i < len(_ts):
                _zone = _co2_zone(_co2[_i])
                _sx, _sy = [_ts[_i]], [_co2[_i]]
                _j = _i + 1
                while _j < len(_ts) and _co2_zone(_co2[_j]) == _zone:
                    _sx.append(_ts[_j]); _sy.append(_co2[_j]); _j += 1
                if _j < len(_ts):   # overlap one point for visual continuity
                    _sx.append(_ts[_j]); _sy.append(_co2[_j])
                _lc, _fc = _co2_zone_colors[_zone]
                fig.add_trace(go.Scatter(
                    x=_sx, y=_sy,
                    name={"blue": "CO2 <650", "green": "CO2 650-1000", "red": "CO2 >1000"}[_zone],
                    legendgroup="co2", showlegend=_zone not in _seen_zones,
                    line=dict(color=_lc, width=2),
                    fill='tozeroy', fillcolor=_fc,
                    hovertemplate="%{y:.0f} ppm<extra></extra>"
                ), row=2, col=1)
                _seen_zones.add(_zone)
                _i = _j
            
            # Temp Track — blue <18°C, green 18–21°C, red >21°C
            _temp_zone_colors = {
                "blue":  "#4A90D9",
                "green": "#27AE60",
                "red":   "#E74C3C",
            }
            def _temp_zone(v):
                return "blue" if v < 18 else ("green" if v <= 21 else "red")

            _tt = list(room_df["timestamp"])
            _tv = list(room_df["temperature"])
            _seen_temp_zones: set = set()
            _ti = 0
            while _ti < len(_tt):
                _zone = _temp_zone(_tv[_ti])
                _sx, _sy = [_tt[_ti]], [_tv[_ti]]
                _tj = _ti + 1
                while _tj < len(_tt) and _temp_zone(_tv[_tj]) == _zone:
                    _sx.append(_tt[_tj]); _sy.append(_tv[_tj]); _tj += 1
                if _tj < len(_tt):
                    _sx.append(_tt[_tj]); _sy.append(_tv[_tj])
                fig.add_trace(go.Scatter(
                    x=_sx, y=_sy,
                    name={"blue": "Temp <18°C", "green": "Temp 18–21°C", "red": "Temp >21°C"}[_zone],
                    legendgroup="temp", showlegend=_zone not in _seen_temp_zones,
                    line=dict(color=_temp_zone_colors[_zone], width=2),
                    hovertemplate="%{y:.1f} °C<extra></extra>"
                ), row=3, col=1)
                _seen_temp_zones.add(_zone)
                _ti = _tj
            
            # Humidity Track — green in [40,60], red outside
            hum = room_df[["timestamp", "humidity"]].copy()
            hum["in_range"] = hum["humidity"].between(40, 60)
            # Split into consecutive segments by in_range value
            hum["segment"] = (hum["in_range"] != hum["in_range"].shift()).cumsum()
            first_seg = True
            for _, seg in hum.groupby("segment", sort=True):
                in_range = seg["in_range"].iloc[0]
                color = "#27AE60" if in_range else "#E74C3C"
                # Prepend last point of previous segment for a continuous line
                idx0 = seg.index[0]
                if idx0 > 0 and idx0 - 1 in hum.index:
                    prev = hum.loc[[idx0 - 1]]
                    seg = pd.concat([prev, seg])
                fig.add_trace(go.Scatter(
                    x=seg["timestamp"], y=seg["humidity"],
                    name="Humidity" if first_seg else None,
                    showlegend=False,
                    line=dict(color=color, width=2),
                    hovertemplate="%{y:.1f}%<extra></extra>"
                ), row=4, col=1)
                first_seg = False

        fig.update_xaxes(tickformat="%H:%M", gridcolor="#f0f0f0", showgrid=True)
        fig.update_yaxes(gridcolor="#f0f0f0", showgrid=True)
        
        fig.update_layout(
            **_base_layout(margin=dict(l=60, r=20, t=30, b=20)),
            barmode="overlay",
            bargap=0,
            showlegend=False
        )

        # Badges for the selected night
        badges = []
        if summary:
            dur_h = (summary.get('total_sec', 0) / 3600)
            badges.append(dbc.Badge(f"Duration: {dur_h:.1f}h", color="info", className="ms-2"))
            if user == "mykhailo" and summary.get('score'):
                badges.append(dbc.Badge(f"Score: {summary['score']}", color="primary", className="ms-2"))
            if summary.get('hr_avg'):
                badges.append(dbc.Badge(f"HR: {summary['hr_avg']:.0f} bpm", color="warning", className="ms-2"))

        return fig, f"Timeline: {date_str}", badges

    # 4. Correlation Scatter Plot
    @app.callback(
        Output("chart-correlation", "figure"),
        Input("user-toggle", "value"),
    )
    def update_correlation(user):
        df = get_correlations(user)
        if df.empty:
            return _empty_fig("No correlation data")
        
        fig = go.Figure()
        color = OURA_COLOR if user == "mykhailo" else APPLE_COLOR
        
        fig.add_trace(go.Scatter(
            x=df["avg_co2"],
            y=df["deep_sec"] / 3600,
            mode="markers",
            marker=dict(
                size=12,
                color=color,
                opacity=0.7,
                line=dict(width=1, color="white")
            ),
            text=df["date"],
            hovertemplate="<b>%{text}</b><br>Avg CO2: %{x:.0f} ppm<br>Deep Sleep: %{y:.1f}h<extra></extra>"
        ))
        
        fig.update_layout(
            **_base_layout(margin=dict(l=50, r=20, t=20, b=50)),
            xaxis=dict(title="Average Nightly CO2 (ppm)", gridcolor="#f5f5f5"),
            yaxis=dict(title="Deep Sleep (hours)", gridcolor="#f5f5f5"),
        )
        return fig
