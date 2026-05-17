"""Dash callbacks — all interactivity for the Sleep Dashboard."""
import numpy as np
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

        bar_color = OURA_COLOR if user == "mykhailo" else APPLE_COLOR

        selected = pd.Timestamp(date_str).date() if date_str else None
        dates = pd.to_datetime(df["date"]).dt.date
        opacities = [1.0 if (selected is None or d == selected) else 0.3 for d in dates]
        line_widths = [2 if (selected is not None and d == selected) else 0 for d in dates]

        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=df["date"],
            y=df["total_sec_h"],
            marker_color=bar_color,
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
            showlegend=False,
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
            return _empty_fig("Click a bar above to see night details"), "Nightly Timeline", html.Div()

        # Fetch data
        if user == "mykhailo":
            stages_df = get_oura_phases(date_str)
            summary = get_oura_day(date_str)
        else:
            stages_df = get_apple_stages(date_str)
            summary = get_apple_day(date_str)
        
        room_df = get_room_night(date_str)
        
        if stages_df.empty:
            return _empty_fig(f"No sleep data for {date_str}"), f"Timeline: {date_str}", html.Div()

        # Subplots configuration (D3 Style: Synchronized Tracks)
        has_room = not room_df.empty
        has_sound = has_room and "sound" in room_df.columns and room_df["sound"].notna().any()
        n_rows = (5 if has_sound else 4) if has_room else 1
        if has_room:
            row_heights = ([0.34, 0.165, 0.165, 0.165, 0.165] if has_sound
                           else [0.4, 0.2, 0.2, 0.2])
        else:
            row_heights = [1.0]
        subplot_titles = (
            ["Sleep Phases", "CO₂ (ppm)", "Temperature (°C)", "Humidity (%)", "Sound (amplitude)"]
            if has_sound else
            (["Sleep Phases", "CO₂ (ppm)", "Temperature (°C)", "Humidity (%)"] if has_room
             else ["Sleep Phases"])
        )

        # Pre-compute tight Y ranges for sensor tracks so variation is visible
        if has_room:
            _co2_v = room_df["co2"].dropna()
            _temp_v = room_df["temperature"].dropna()
            _hum_v = room_df["humidity"].dropna()
            _co2_ymin = float(_co2_v.min()) * 0.97 if len(_co2_v) else 0
            _co2_ymax = float(_co2_v.max()) * 1.05 if len(_co2_v) else 1200
            _temp_pad = max(0.3, float(_temp_v.max() - _temp_v.min()) * 0.15) if len(_temp_v) else 1.0
            _temp_ymin = float(_temp_v.min()) - _temp_pad if len(_temp_v) else 15.0
            _temp_ymax = float(_temp_v.max()) + _temp_pad if len(_temp_v) else 25.0
            _hum_pad = max(0.5, float(_hum_v.max() - _hum_v.min()) * 0.15) if len(_hum_v) else 2.0
            _hum_ymin = float(_hum_v.min()) - _hum_pad if len(_hum_v) else 30.0
            _hum_ymax = float(_hum_v.max()) + _hum_pad if len(_hum_v) else 70.0

        fig = make_subplots(
            rows=n_rows, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.06,
            row_heights=row_heights,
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
            range=[0.5, 4.8],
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
            hum["segment"] = (hum["in_range"] != hum["in_range"].shift()).cumsum()
            first_seg = True
            for _, seg in hum.groupby("segment", sort=True):
                in_range = seg["in_range"].iloc[0]
                color = "#27AE60" if in_range else "#E74C3C"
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

            # Sound Track (row 5) — filled area, colored by noise level.
            # Values are raw amplitude (sound_max - sound_min per interval), NOT dB.
            # Y axis clipped at 3000 to show quiet-room detail.
            # Red = loud event (> 7000), blue = background noise (≤ 7000).
            SOUND_LOUD_THRESHOLD = 7000
            SOUND_Y_MIN = 3000
            if has_sound:
                _st = list(room_df["timestamp"])
                _sv = [max(v, SOUND_Y_MIN) for v in room_df["sound"].ffill().fillna(0)]

                def _sound_zone(v):
                    return "loud" if v > SOUND_LOUD_THRESHOLD else "quiet"

                _seen_sound_zones: set = set()
                _si = 0
                while _si < len(_st):
                    _zone = _sound_zone(_sv[_si])
                    _sx2, _sy2 = [_st[_si]], [_sv[_si]]
                    _sj = _si + 1
                    while _sj < len(_st) and _sound_zone(_sv[_sj]) == _zone:
                        _sx2.append(_st[_sj]); _sy2.append(_sv[_sj]); _sj += 1
                    if _sj < len(_st):
                        _sx2.append(_st[_sj]); _sy2.append(_sv[_sj])
                    _lc = "#E74C3C" if _zone == "loud" else "#2980B9"
                    _fc = "rgba(231,76,60,0.35)" if _zone == "loud" else "rgba(52,152,219,0.15)"
                    fig.add_trace(go.Scatter(
                        x=_sx2, y=_sy2,
                        mode="lines",
                        fill="tozeroy",
                        fillcolor=_fc,
                        line=dict(color=_lc, width=1.5),
                        name="Sound — loud (>7000)" if _zone == "loud" else "Sound — quiet",
                        showlegend=_zone not in _seen_sound_zones,
                        hovertemplate="%{y:.0f} (raw amplitude)<extra></extra>",
                    ), row=5, col=1)
                    _seen_sound_zones.add(_zone)
                    _si = _sj

                _sv_max = max(_sv) if _sv else SOUND_LOUD_THRESHOLD
                fig.update_yaxes(range=[SOUND_Y_MIN, max(_sv_max * 1.1, SOUND_LOUD_THRESHOLD * 1.1)], row=5, col=1)

        # Per-track metadata: label, unit, row background tint, badge background, accent color
        _TRACK_INFO = [
            ("Sleep Phases", "",           "rgba(123,104,238,0.05)", "rgba(123,104,238,0.12)", "#7B68EE"),
            ("CO₂",          "ppm",        "rgba(39,174,96,0.05)",   "rgba(39,174,96,0.12)",   "#27AE60"),
            ("Temperature",  "°C",         "rgba(230,126,34,0.05)",  "rgba(230,126,34,0.12)",  "#E67E22"),
            ("Humidity",     "%",          "rgba(41,128,185,0.05)",  "rgba(41,128,185,0.12)",  "#2980B9"),
            ("Sound",        "amplitude",  "rgba(127,140,141,0.05)", "rgba(127,140,141,0.12)", "#7F8C8D"),
        ]
        _active_tracks = _TRACK_INFO[:(5 if has_sound else 4) if has_room else 1]
        _row_axes = ["yaxis", "yaxis2", "yaxis3", "yaxis4", "yaxis5"]
        _yref_domains = ["y domain", "y2 domain", "y3 domain", "y4 domain", "y5 domain"]

        # Tight Y ranges for sensor rows
        if has_room:
            fig.update_yaxes(range=[_co2_ymin, _co2_ymax], nticks=4, row=2, col=1)
            fig.update_yaxes(range=[_temp_ymin, _temp_ymax], nticks=4, row=3, col=1)
            fig.update_yaxes(range=[_hum_ymin, _hum_ymax], nticks=4, row=4, col=1)

        # Per-track colored backgrounds, separator lines, and badge annotations
        for _ri, (_lbl, _unit, _row_bg, _badge_bg, _clr) in enumerate(_active_tracks):
            _ax = getattr(fig.layout, _row_axes[_ri])
            if _ax.domain:
                fig.add_shape(type="rect", xref="paper", yref="paper",
                              x0=0, x1=1, y0=_ax.domain[0], y1=_ax.domain[1],
                              fillcolor=_row_bg, line_width=0, layer="below")
                if _ri < n_rows - 1:
                    fig.add_shape(type="line", xref="paper", yref="paper",
                                  x0=0, x1=1, y0=_ax.domain[0], y1=_ax.domain[0],
                                  line=dict(color="#d0d0d0", width=1.5))
            _badge = f"<b>{_lbl}</b>" + (f"  <span style='color:#999;font-size:9px'>({_unit})</span>" if _unit else "")
            fig.add_annotation(
                x=0.01, xref="x domain",
                y=0.97, yref=_yref_domains[_ri],
                xanchor="left", yanchor="top",
                text=_badge,
                font=dict(size=10, color=_clr),
                bgcolor=_badge_bg,
                bordercolor=_clr,
                borderwidth=1,
                borderpad=3,
                showarrow=False,
            )

        sleep_start = stages_df["start_time"].min()
        sleep_end = (stages_df["start_time"] + pd.to_timedelta(stages_df["duration_sec"], unit="s")).max()
        x_min = sleep_start - pd.Timedelta(hours=1)
        x_max = sleep_end + pd.Timedelta(hours=1)

        fig.update_xaxes(tickformat="%H:%M", gridcolor="#f0f0f0", showgrid=True,
                         range=[x_min, x_max])
        fig.update_yaxes(gridcolor="#f0f0f0", showgrid=True)
        
        fig.update_layout(
            **_base_layout(margin=dict(l=70, r=20, t=20, b=20)),
            barmode="overlay",
            bargap=0,
            showlegend=False
        )

        # Row 1: Sleep summary
        row_sleep = []
        if summary:
            dur_h = summary.get('total_sec', 0) / 3600
            row_sleep.append(dbc.Badge(f"⏱ {dur_h:.1f}h", color="info", className="me-1",
                                       title="Total sleep duration"))
            if user == "mykhailo" and summary.get('score'):
                row_sleep.append(dbc.Badge(f"★ {summary['score']}", color="primary", className="me-1",
                                           title="Oura sleep score"))
            if summary.get('hr_avg'):
                row_sleep.append(dbc.Badge(f"♥ {summary['hr_avg']:.0f} bpm", color="warning", className="me-1",
                                           title="Average heart rate"))
            if summary.get('hrv_avg'):
                row_sleep.append(dbc.Badge(f"HRV {summary['hrv_avg']:.0f} ms", color="secondary", className="me-1",
                                           title="Average HRV"))

        # Row 2: Sleep stage breakdown
        row_stages = []
        if not stages_df.empty:
            stage_totals = stages_df.groupby("stage")["duration_sec"].sum()
            total_sec_stages = stage_totals.sum()
            for stage, color_map in [("Deep", "dark"), ("REM", "primary"), ("Light", "info"), ("Awake", "secondary")]:
                if stage in stage_totals and total_sec_stages > 0:
                    pct = stage_totals[stage] / total_sec_stages * 100
                    mins = int(stage_totals[stage] / 60)
                    row_stages.append(dbc.Badge(
                        f"{stage} {pct:.0f}% ({mins}m)",
                        color=color_map, className="me-1",
                        title=f"{stage} sleep",
                    ))

        # Row 3: Room sensor stats
        row_env = []
        if has_room:
            co2_vals = room_df["co2"].dropna()
            temp_vals = room_df["temperature"].dropna()
            hum_vals = room_df["humidity"].dropna()
            if len(co2_vals):
                row_env.append(dbc.Badge(
                    f"CO₂ ø{co2_vals.mean():.0f} ppm",
                    color="success", className="me-1",
                    title=f"CO₂: min {co2_vals.min():.0f} / max {co2_vals.max():.0f} ppm",
                ))
            if len(temp_vals):
                row_env.append(dbc.Badge(
                    f"🌡 ø{temp_vals.mean():.1f}°C",
                    color="warning", className="me-1",
                    title=f"Temp: min {temp_vals.min():.1f} / max {temp_vals.max():.1f} °C",
                ))
            if len(hum_vals):
                row_env.append(dbc.Badge(
                    f"💧 ø{hum_vals.mean():.0f}%",
                    color="info", className="me-1",
                    title=f"Humidity: min {hum_vals.min():.0f} / max {hum_vals.max():.0f} %",
                ))

        badge_block = html.Div([
            html.Div(row_sleep,  className="d-flex justify-content-end flex-wrap mb-1"),
            html.Div(row_stages, className="d-flex justify-content-end flex-wrap mb-1"),
            html.Div(row_env,    className="d-flex justify-content-end flex-wrap"),
        ]) if (row_sleep or row_stages or row_env) else html.Div()

        return fig, f"Timeline: {date_str}", badge_block

    # 4. Correlation Heatmap (Environment × Sleep metrics)
    @app.callback(
        Output("chart-corr-heatmap", "figure"),
        Input("user-toggle", "value"),
    )
    def update_corr_heatmap(user):
        df = get_correlations(user)
        if df.empty:
            return _empty_fig("No data for correlation matrix")

        df["deep_sec_h"]  = df["deep_sec"]  / 3600
        df["rem_sec_h"]   = df["rem_sec"]   / 3600
        df["total_sec_h"] = df["total_sec"] / 3600

        env_cols = ["avg_co2", "avg_temp", "avg_humidity", "avg_sound"]
        sleep_cols = ["score", "deep_sec_h", "rem_sec_h", "efficiency", "total_sec_h", "hrv_avg"]

        env_labels = {
            "avg_co2": "CO₂ (ppm)", "avg_temp": "Temp (°C)",
            "avg_humidity": "Humidity (%)", "avg_sound": "Sound (amplitude)",
        }
        sleep_labels = {
            "score": "Sleep Score", "deep_sec_h": "Deep Sleep",
            "rem_sec_h": "REM Sleep", "efficiency": "Efficiency",
            "total_sec_h": "Total Sleep", "hrv_avg": "HRV",
        }

        avail_env   = [c for c in env_cols   if c in df.columns and df[c].notna().sum() > 2]
        avail_sleep = [c for c in sleep_cols if c in df.columns and df[c].notna().sum() > 2]

        if not avail_env or not avail_sleep:
            return _empty_fig("Not enough data for correlation matrix")

        corr = df[avail_env + avail_sleep].corr()
        sub = corr.loc[avail_env, avail_sleep]

        z = sub.values
        text_vals = [
            [f"{v:.2f}" if not np.isnan(v) else "" for v in row]
            for row in z
        ]

        fig = go.Figure(go.Heatmap(
            z=z,
            x=[sleep_labels[c] for c in avail_sleep],
            y=[env_labels[c]   for c in avail_env],
            colorscale="RdBu",
            reversescale=True,   # red = negative, blue = positive
            zmid=0, zmin=-1, zmax=1,
            text=text_vals,
            texttemplate="%{text}",
            textfont=dict(size=11),
            hovertemplate="<b>%{y} ↔ %{x}</b><br>Pearson r = %{z:.3f}<extra></extra>",
            showscale=True,
            colorbar=dict(
                title="r", thickness=12, len=0.8,
                tickvals=[-1, -0.5, 0, 0.5, 1],
                ticktext=["-1", "-0.5", "0", "0.5", "1"],
            ),
        ))

        n = len(df.dropna(subset=avail_env + avail_sleep, how="all"))
        fig.update_layout(
            **_base_layout(margin=dict(l=100, r=20, t=30, b=60)),
            title=dict(
                text=f"Pearson r — {n} nights of data",
                font=dict(size=10, color="#888"), x=1, xanchor="right",
            ),
            xaxis=dict(side="bottom", tickangle=-20),
            yaxis=dict(autorange="reversed"),
        )
        return fig
