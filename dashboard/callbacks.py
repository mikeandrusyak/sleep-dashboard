"""Dash callbacks — all interactivity for the Sleep Dashboard.

The plotting logic itself lives in ``dashboard/figures.py`` so that the static
export (``build_static.py``) renders exactly the same charts.
"""
import dash_bootstrap_components as dbc
from dash import Input, Output, html, no_update

from dashboard.figures import build_corr_heatmap, build_night, build_overview


def _render_badges(badge_rows: list[list[dict]]) -> html.Div:
    """Turn the front-end agnostic badge spec into Bootstrap badges."""
    rows = [r for r in badge_rows if r]
    if not rows:
        return html.Div()

    classes = ["d-flex justify-content-end flex-wrap mb-1",
               "d-flex justify-content-end flex-wrap mb-1",
               "d-flex justify-content-end flex-wrap"]
    return html.Div([
        html.Div(
            [dbc.Badge(b["text"], color=b["color"], className="me-1", title=b["title"])
             for b in row],
            className=classes[i],
        )
        for i, row in enumerate(badge_rows)
    ])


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
        return build_overview(user, date_str)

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
        fig, title, badge_rows = build_night(date_str, user)
        return fig, title, _render_badges(badge_rows)

    # 4. Correlation Heatmap (Environment × Sleep metrics)
    @app.callback(
        Output("chart-corr-heatmap", "figure"),
        Input("user-toggle", "value"),
    )
    def update_corr_heatmap(user):
        return build_corr_heatmap(user)
