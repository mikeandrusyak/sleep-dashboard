"""Dash callbacks — all interactivity for the Sleep Dashboard."""
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import dash_bootstrap_components as dbc
from dash import Input, Output, State, callback, html, no_update
from dashboard.queries import (
    get_apple_stages,
    get_apple_range,
    get_oura_day,
    get_oura_range,
    get_oura_phases,
    get_room_night,
)
from dashboard.layout import APPLE_COLOR, OURA_COLOR, OURA_STAGE_COLORS

# ── helpers ───────────────────────────────────────────────────────────────────

def _fmt_hm(seconds: int | float | None) -> str:
    if seconds is None:
        return "—"
    h, m = divmod(int(seconds) // 60, 60)
    return f"{h}h {m:02d}m"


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
        font=dict(family="Inter, system-ui, sans-serif", size=12),
        margin=kwargs.pop("margin", dict(l=40, r=20, t=20, b=40)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        **kwargs,
    )


# ── Chart 1: timeline ─────────────────────────────────────────────────────────

def register_callbacks(app):

    @app.callback(
        Output("chart-timeline", "figure"),
        Input("date-from", "date"),
        Input("date-to", "date"),
    )
    def update_timeline(date_from, date_to):
        oura = get_oura_range(date_from, date_to)
        apple = get_apple_range(date_from, date_to)

        fig = go.Figure()

        if not oura.empty:
            fig.add_trace(go.Bar(
                name="Oura sleep",
                x=oura["date"],
                y=oura["total_sec_h"],
                marker_color=OURA_COLOR,
                opacity=0.85,
                yaxis="y1",
                customdata=oura[["total_sec", "score"]].values,
                hovertemplate=(
                    "<b>%{x|%d %b}</b><br>"
                    "Sleep: %{customdata[0]:.0f}s (%{y:.1f}h)<br>"
                    "Score: %{customdata[1]}<extra>Oura</extra>"
                ),
            ))
            fig.add_trace(go.Scatter(
                name="Oura score",
                x=oura["date"],
                y=oura["score"],
                mode="lines+markers",
                line=dict(color=OURA_COLOR, width=2, dash="dot"),
                marker=dict(size=6),
                yaxis="y2",
                hovertemplate="Score: <b>%{y}</b><extra>Oura score</extra>",
            ))

        if not apple.empty:
            fig.add_trace(go.Bar(
                name="Apple sleep",
                x=apple["date"],
                y=apple["total_sec_h"],
                marker_color=APPLE_COLOR,
                opacity=0.85,
                yaxis="y1",
                customdata=apple["total_sec"].values,
                hovertemplate=(
                    "<b>%{x|%d %b}</b><br>"
                    "Sleep: %{customdata:.0f}s (%{y:.1f}h)<extra>Apple</extra>"
                ),
            ))

        fig.update_layout(
            **_base_layout(),
            barmode="group",
            yaxis=dict(title="Sleep (h)", gridcolor="#eee", zeroline=False),
            yaxis2=dict(
                title="Oura Score",
                overlaying="y",
                side="right",
                range=[40, 100],
                showgrid=False,
            ),
            xaxis=dict(gridcolor="#eee"),
            clickmode="event+select",
        )
        return fig

    # ── Store: capture clicked date from timeline ───────────────────────────

    @app.callback(
        Output("selected-date", "data"),
        Input("chart-timeline", "clickData"),
        prevent_initial_call=True,
    )
    def capture_click(click_data):
        if not click_data:
            return no_update
        point = click_data["points"][0]
        raw = point.get("x", "")
        # Plotly returns ISO datetime string; keep only the date part
        return str(raw)[:10]

    # ── Night label ─────────────────────────────────────────────────────────

    @app.callback(
        Output("selected-night-label", "children"),
        Input("selected-date", "data"),
    )
    def update_night_label(date_str):
        if not date_str:
            return "← Click a bar above to explore a specific night"
        from datetime import date as dt_date
        d = dt_date.fromisoformat(date_str)
        return f"Night of {d.strftime('%A, %d %B %Y')}"

    # ── Shared somnogram helpers ─────────────────────────────────────────────
    _STAGE_LEVEL = {"Deep": 1, "Light": 2, "REM": 3, "Awake": 4}
    _STAGE_COLOR = {"Deep": "#1565C0", "Light": "#42A5F5", "REM": "#7E57C2", "Awake": "#BDBDBD"}
    _STAGE_ORDER = ["Deep", "Light", "REM", "Awake"]

    def _add_somnogram_traces(fig, df, row, added_to_legend):
        """Add vertical bar somnogram traces from a DataFrame with start_time/end_time/stage."""
        for stage in _STAGE_ORDER:
            subset = df[df["stage"] == stage]
            if subset.empty:
                continue
            level = _STAGE_LEVEL[stage]
            color = _STAGE_COLOR[stage]
            mid = subset["start_time"] + pd.to_timedelta(subset["duration_sec"] / 2, unit="s")
            fig.add_trace(go.Bar(
                name=stage,
                legendgroup=stage,
                showlegend=(stage not in added_to_legend),
                x=mid,
                y=[level] * len(subset),
                width=subset["duration_sec"].values * 1000,
                marker_color=color,
                base=0,
                customdata=list(zip(
                    subset["start_time"].dt.strftime("%H:%M"),
                    subset["end_time"].dt.strftime("%H:%M"),
                    (subset["duration_sec"] // 60).astype(int),
                )),
                hovertemplate=(
                    f"<b>{stage}</b><br>"
                    "%{customdata[0]} – %{customdata[1]}<br>"
                    "%{customdata[2]} min<extra></extra>"
                ),
            ), row=row, col=1)
            added_to_legend.add(stage)

    # ── Chart 2: Combined Oura + Apple somnogram ─────────────────────────────

    @app.callback(
        Output("chart-hypnogram", "figure"),
        Output("apple-sleep-summary", "children"),
        Input("selected-date", "data"),
    )
    def update_hypnogram(date_str):
        if not date_str:
            return _empty_fig("Select a night above"), []

        oura_df  = get_oura_phases(date_str)
        apple_df = get_apple_stages(date_str)
        has_oura  = not oura_df.empty
        has_apple = not apple_df.empty

        if not has_oura and not has_apple:
            return _empty_fig("No sleep stage data for this night"), []

        # ── Apple metrics header ──────────────────────────────────────────────
        summary = []
        if has_apple:
            asleep_sec   = apple_df.loc[apple_df["stage"] != "Awake", "duration_sec"].sum()
            duration_sec = (apple_df["end_time"].max() - apple_df["start_time"].min()).total_seconds()
            summary = dbc.Row([
                dbc.Col([
                    html.Div("TIME ASLEEP", className="text-muted fw-semibold",
                             style={"fontSize": "0.7rem", "letterSpacing": "0.05em"}),
                    html.Div(_fmt_hm(asleep_sec), className="fw-bold",
                             style={"fontSize": "1.6rem", "lineHeight": "1.2"}),
                    html.Div(f"Total duration {_fmt_hm(duration_sec)}", className="text-muted",
                             style={"fontSize": "0.8rem"}),
                ], width="auto"),
            ], className="mb-2 ps-1")

        # ── Subplot layout ────────────────────────────────────────────────────
        rows    = [r for r, flag in [("Oura", has_oura), ("Apple", has_apple)] if flag]
        n_rows  = len(rows)
        ytitles = {"Oura": "Oura Ring", "Apple": "Apple Watch"}

        fig = make_subplots(
            rows=n_rows, cols=1,
            shared_xaxes=True,
            row_heights=[1 / n_rows] * n_rows,
            vertical_spacing=0.08,
            subplot_titles=[ytitles[r] for r in rows],
        )

        _YTICK = dict(
            tickmode="array",
            tickvals=[1, 2, 3, 4],
            ticktext=["Deep", "Light", "REM", "Awake"],
            range=[0, 5],
            gridcolor="#eee",
        )

        added_to_legend: set = set()
        for idx, source in enumerate(rows, start=1):
            df = oura_df if source == "Oura" else apple_df
            _add_somnogram_traces(fig, df, row=idx, added_to_legend=added_to_legend)
            fig.update_yaxes(**_YTICK, row=idx, col=1)
            fig.update_xaxes(type="date", tickformat="%H:%M", gridcolor="#eee", row=idx, col=1)

        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Inter, system-ui, sans-serif", size=11),
            margin=dict(l=60, r=20, t=30, b=30),
            barmode="overlay",
            bargap=0,
            bargroupgap=0,
            legend=dict(orientation="h", yanchor="top", y=-0.05, xanchor="left", x=0),
        )
        return fig, summary

    # ── Chart 2b: Oura Donut + metric badges ────────────────────────────────

    @app.callback(
        Output("chart-oura-donut", "figure"),
        Output("oura-metrics", "children"),
        Input("selected-date", "data"),
    )
    def update_oura_detail(date_str):
        if not date_str:
            return _empty_fig("Select a night above"), []

        rec = get_oura_day(date_str)
        if not rec:
            return _empty_fig("No Oura data for this night"), []

        labels = ["Deep", "REM", "Light", "Awake"]
        values = [rec["deep_sec"], rec["rem_sec"], rec["light_sec"], rec["awake_sec"]]
        colors = [OURA_STAGE_COLORS[k] for k in ["deep", "rem", "light", "awake"]]

        fig = go.Figure(go.Pie(
            labels=labels,
            values=values,
            marker=dict(colors=colors),
            hole=0.45,
            hovertemplate="%{label}: %{value:.0f}s (%{percent})<extra></extra>",
            textinfo="label+percent",
        ))
        fig.update_layout(
            **_base_layout(margin=dict(l=0, r=0, t=10, b=0)),
            title=dict(text="Oura — Stage breakdown", font=dict(size=12), x=0.02),
            showlegend=False,
        )

        # Metric badges
        badges = dbc.Row(
            [
                _badge("Score", rec.get("score"), color="primary"),
                _badge("Efficiency", f"{rec.get('efficiency')}%", color="success"),
                _badge("Total", _fmt_hm(rec.get("total_sec")), color="secondary"),
                _badge("HRV", f"{rec.get('hrv_avg'):.0f} ms" if rec.get("hrv_avg") else "—", color="info"),
                _badge("HR", f"{rec.get('hr_avg'):.0f} bpm" if rec.get("hr_avg") else "—", color="warning"),
                _badge("Breath", f"{rec.get('breath_avg'):.1f}/m" if rec.get("breath_avg") else "—", color="light"),
            ],
            className="g-1",
        )
        return fig, badges

    # ── Chart 3: Room sensors ────────────────────────────────────────────────

    @app.callback(
        Output("chart-room", "figure"),
        Input("selected-date", "data"),
    )
    def update_room(date_str):
        if not date_str:
            return _empty_fig("Select a night above")

        df = get_room_night(date_str)
        if df.empty:
            return _empty_fig("🏠 Room sensor data not yet available\n(ThingSpeak sync pending)")

        fig = go.Figure()
        traces = [
            ("temperature", "Temperature (°C)", "#E74C3C"),
            ("co2",         "CO₂ (ppm)",         "#2ECC71"),
            ("humidity",    "Humidity (%)",        "#3498DB"),
        ]
        for col, label, color in traces:
            if col in df.columns and df[col].notna().any():
                fig.add_trace(go.Scatter(
                    x=df["timestamp"], y=df[col],
                    name=label,
                    mode="lines",
                    line=dict(color=color, width=2),
                    hovertemplate=f"{label}: <b>%{{y:.1f}}</b> @ %{{x|%H:%M}}<extra></extra>",
                ))

        fig.update_layout(
            **_base_layout(),
            xaxis=dict(tickformat="%H:%M", gridcolor="#eee", title="Time"),
            yaxis=dict(gridcolor="#eee"),
            title=dict(text="Bedroom conditions during sleep", font=dict(size=12), x=0),
        )
        return fig


def _badge(label: str, value, color: str = "secondary") -> dbc.Col:
    return dbc.Col(
        dbc.Badge(
            [html.Small(f"{label} ", className="text-white-50"), html.Strong(str(value) if value is not None else "—")],
            color=color,
            className="px-2 py-1",
        ),
        width="auto",
    )
