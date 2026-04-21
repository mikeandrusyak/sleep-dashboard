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

        # CO₂ quality dots — one marker per bar showing avg nightly air quality
        corr_df = get_correlations(user)
        if not corr_df.empty:
            corr_df["date"] = pd.to_datetime(corr_df["date"])
            merged = df[["date", "total_sec_h"]].merge(
                corr_df[["date", "avg_co2"]], on="date", how="left"
            )

            def _co2_dot_color(v):
                if pd.isna(v): return "rgba(0,0,0,0)"
                return "#4A90D9" if v < 650 else ("#27AE60" if v < 1000 else "#E74C3C")

            dot_colors = [_co2_dot_color(v) for v in merged["avg_co2"]]
            dot_y = [h + 0.18 for h in merged["total_sec_h"]]
            dot_text = [
                f"CO₂: {v:.0f} ppm" if not pd.isna(v) else ""
                for v in merged["avg_co2"]
            ]
            dot_opacities = [1.0 if (selected is None or d == selected) else 0.3 for d in dates]

            fig.add_trace(go.Scatter(
                x=df["date"],
                y=dot_y,
                mode="markers",
                marker=dict(size=7, color=dot_colors, line=dict(width=1, color="white")),
                opacity=1.0,
                text=dot_text,
                hovertemplate="%{text}<extra></extra>",
                showlegend=False,
                name="CO₂ Quality",
            ))
            # Apply per-point opacity via customdata workaround — rebuild with opacity list
            fig.data[-1].marker.opacity = dot_opacities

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
        has_sound = has_room and "sound" in room_df.columns and room_df["sound"].notna().any()
        n_rows = (5 if has_sound else 4) if has_room else 1
        if has_room:
            row_heights = ([0.34, 0.165, 0.165, 0.165, 0.165] if has_sound
                           else [0.4, 0.2, 0.2, 0.2])
        else:
            row_heights = [1.0]
        subplot_titles = (
            ["Sleep Phases", "CO₂ (ppm)", "Temperature (°C)", "Humidity (%)", "Sound (dB)"]
            if has_sound else
            (["Sleep Phases", "CO₂ (ppm)", "Temperature (°C)", "Humidity (%)"] if has_room
             else ["Sleep Phases"])
        )

        fig = make_subplots(
            rows=n_rows, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.04,
            row_heights=row_heights,
            subplot_titles=subplot_titles,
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

            # Sound Track (row 5) — filled area + threshold reference lines
            if has_sound:
                _st = list(room_df["timestamp"])
                _sv = list(room_df["sound"].ffill().fillna(0))
                fig.add_trace(go.Scatter(
                    x=_st, y=_sv,
                    mode="lines",
                    fill="tozeroy",
                    fillcolor="rgba(52, 152, 219, 0.2)",
                    line=dict(color="#2980B9", width=1.5),
                    name="Sound (dB)",
                    hovertemplate="%{y:.0f} dB<extra></extra>",
                ), row=5, col=1)
                # threshold reference lines
                _x_range = [_st[0], _st[-1]] if _st else []
                for _thresh, _color, _label in [
                    (40, "#27AE60", "40 dB"),
                    (60, "#E74C3C", "60 dB"),
                ]:
                    fig.add_trace(go.Scatter(
                        x=_x_range, y=[_thresh, _thresh],
                        mode="lines",
                        line=dict(color=_color, width=1, dash="dot"),
                        name=_label,
                        hoverinfo="skip",
                        showlegend=False,
                    ), row=5, col=1)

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

    # 4. Correlation Scatter Plot (CO₂ vs Deep Sleep + trend line)
    @app.callback(
        Output("chart-correlation", "figure"),
        Input("user-toggle", "value"),
    )
    def update_correlation(user):
        df = get_correlations(user)
        if df.empty:
            return _empty_fig("No correlation data")

        valid = df[["avg_co2", "deep_sec"]].dropna()
        deep_h = valid["deep_sec"] / 3600
        color = OURA_COLOR if user == "mykhailo" else APPLE_COLOR

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=valid["avg_co2"],
            y=deep_h,
            mode="markers",
            marker=dict(size=12, color=color, opacity=0.7, line=dict(width=1, color="white")),
            text=df.loc[valid.index, "date"],
            hovertemplate="<b>%{text}</b><br>CO₂: %{x:.0f} ppm<br>Deep: %{y:.1f}h<extra></extra>",
        ))

        # Trend line + R²
        r2_label = ""
        if len(valid) >= 3:
            m, b = np.polyfit(valid["avg_co2"], deep_h, 1)
            x_line = np.linspace(valid["avg_co2"].min(), valid["avg_co2"].max(), 80)
            y_line = m * x_line + b
            y_pred = m * valid["avg_co2"] + b
            ss_res = ((deep_h - y_pred) ** 2).sum()
            ss_tot = ((deep_h - deep_h.mean()) ** 2).sum()
            r2 = max(0.0, 1 - ss_res / ss_tot) if ss_tot > 0 else 0.0
            r2_label = f"R² = {r2:.2f}"
            fig.add_trace(go.Scatter(
                x=x_line, y=y_line,
                mode="lines",
                line=dict(color="#888", width=1.5, dash="dash"),
                showlegend=False,
                hoverinfo="skip",
            ))
            fig.add_annotation(
                text=r2_label,
                xref="paper", yref="paper", x=0.97, y=0.97,
                showarrow=False, font=dict(size=10, color="#666"),
                xanchor="right", yanchor="top",
            )

        direction = "↓ Deep with more CO₂" if len(valid) >= 3 and m < 0 else "CO₂ vs Deep Sleep"
        fig.update_layout(
            **_base_layout(margin=dict(l=50, r=20, t=30, b=50)),
            title=dict(text=direction, font=dict(size=11), x=0.5),
            xaxis=dict(title="Avg Nightly CO₂ (ppm)", gridcolor="#f5f5f5"),
            yaxis=dict(title="Deep Sleep (h)", gridcolor="#f5f5f5"),
        )
        return fig

    # 5. Correlation Heatmap (Environment × Sleep metrics)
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
            "avg_humidity": "Humidity (%)", "avg_sound": "Sound (dB)",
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
