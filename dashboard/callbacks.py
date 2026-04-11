"""Dash callbacks — all interactivity for the Sleep Dashboard."""
import plotly.graph_objects as go
import dash_bootstrap_components as dbc
from dash import Input, Output, State, callback, html, no_update
from dashboard.queries import (
    get_apple_stages,
    get_apple_range,
    get_oura_day,
    get_oura_range,
    get_room_night,
)
from dashboard.layout import APPLE_COLOR, OURA_COLOR, OURA_STAGE_COLORS, STAGE_COLORS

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

    # ── Chart 2a: Apple Hypnogram ────────────────────────────────────────────

    @app.callback(
        Output("chart-hypnogram", "figure"),
        Input("selected-date", "data"),
    )
    def update_hypnogram(date_str):
        if not date_str:
            return _empty_fig("Select a night above")

        stages = get_apple_stages(date_str)
        if stages.empty:
            return _empty_fig("No Apple Watch data for this night")

        fig = go.Figure()
        for _, row in stages.iterrows():
            color = STAGE_COLORS.get(row["stage"], "#ccc")
            fig.add_trace(go.Bar(
                name=row["stage"],
                x=[row["duration_sec"] * 1000],  # ms for Plotly date axis
                y=["Apple"],
                base=[row["start_time"]],
                orientation="h",
                marker_color=color,
                showlegend=False,
                hovertemplate=(
                    f"<b>{row['stage']}</b><br>"
                    f"{row['start_time'].strftime('%H:%M')} – {row['end_time'].strftime('%H:%M')}<br>"
                    f"Duration: {int(row['duration_sec'] // 60)}min<extra></extra>"
                ),
            ))

        # Legend entries (one per stage type)
        for stage, color in STAGE_COLORS.items():
            fig.add_trace(go.Bar(
                name=stage, x=[None], y=["Apple"],
                marker_color=color, showlegend=True, orientation="h",
            ))

        fig.update_layout(
            **_base_layout(margin=dict(l=60, r=20, t=10, b=30)),
            barmode="stack",
            xaxis=dict(type="date", tickformat="%H:%M", gridcolor="#eee", title="Time"),
            yaxis=dict(visible=True),
            title=dict(text="Apple Watch — Hypnogram", font=dict(size=12), x=0),
        )
        return fig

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
