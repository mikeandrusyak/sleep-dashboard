"""Dash application layout for the Sleep Dashboard."""
from datetime import date, timedelta

import dash_bootstrap_components as dbc
from dash import dcc, html

from dashboard.queries import get_available_dates

# Colour palette
OURA_COLOR = "#4A90D9"   # blue
APPLE_COLOR = "#E87AA0"  # pink

STAGE_COLORS = {
    "Deep":  "#2C5F8A",
    "REM":   "#9B59B6",
    "Light": "#5DADE2",
    "Awake": "#E74C3C",
}

OURA_STAGE_COLORS = {
    "deep":  "#2C5F8A",
    "rem":   "#9B59B6",
    "light": "#5DADE2",
    "awake": "#E74C3C",
}


def _date_picker(available_dates: list[str]) -> dbc.Row:
    if not available_dates:
        min_d = max_d = str(date.today())
    else:
        min_d, max_d = available_dates[0], available_dates[-1]

    default_start = str(
        (date.fromisoformat(max_d) - timedelta(days=6)).isoformat()
    )

    today = str(date.today())

    return dbc.Row(
        dbc.Col(
            dbc.Card(
                dbc.CardBody(
                    dbc.Row([
                        dbc.Col(html.Label("From:", className="fw-semibold mt-1"), width="auto"),
                        dbc.Col(
                            dcc.DatePickerSingle(
                                id="date-from",
                                min_date_allowed=min_d,
                                max_date_allowed=today,
                                date=default_start,
                                display_format="DD MMM YYYY",
                            ),
                            width="auto",
                        ),
                        dbc.Col(html.Label("To:", className="fw-semibold mt-1"), width="auto"),
                        dbc.Col(
                            dcc.DatePickerSingle(
                                id="date-to",
                                min_date_allowed=min_d,
                                max_date_allowed=today,
                                date=max_d,
                                display_format="DD MMM YYYY",
                            ),
                            width="auto",
                        ),
                        dbc.Col(
                            dbc.Badge(
                                "Click a bar to see night details",
                                color="secondary",
                                className="mt-2",
                            ),
                            width="auto",
                        ),
                    ], align="center", className="g-2"),
                ),
                className="mb-2 border-0 bg-light",
            ),
        ),
        className="mb-1",
    )


def create_layout() -> html.Div:
    available_dates = get_available_dates()

    return html.Div(
        [
            # ── Header ──────────────────────────────────────────────────────
            dbc.NavbarSimple(
                brand="🌙 Sleep Dashboard",
                brand_style={"fontSize": "1.3rem", "fontWeight": "700"},
                color="dark",
                dark=True,
                className="mb-3",
            ),

            dbc.Container(
                [
                    # ── Date picker ─────────────────────────────────────────
                    _date_picker(available_dates),

                    # ── Chart 1: Daily Overview ──────────────────────────────
                    dbc.Row(
                        dbc.Col(
                            dbc.Card(
                                [
                                    dbc.CardHeader(
                                        html.H6("Daily Sleep Overview", className="mb-0 fw-bold")
                                    ),
                                    dbc.CardBody(
                                        dcc.Graph(
                                            id="chart-timeline",
                                            config={"displayModeBar": False},
                                            style={"height": "320px"},
                                        )
                                    ),
                                ],
                                className="shadow-sm",
                            ),
                        ),
                        className="mb-3",
                    ),

                    # ── Selected night label ─────────────────────────────────
                    dbc.Row(
                        dbc.Col(
                            html.Div(
                                id="selected-night-label",
                                className="text-muted fst-italic mb-2 ps-1",
                            )
                        )
                    ),

                    # ── Charts 2 + 3 ────────────────────────────────────────
                    dbc.Row(
                        [
                            # Chart 2 — Night detail (stages)
                            dbc.Col(
                                dbc.Card(
                                    [
                                        dbc.CardHeader(
                                            html.H6("Night Detail — Sleep Stages", className="mb-0 fw-bold")
                                        ),
                                        dbc.CardBody(
                                            [
                                                # Apple sleep summary (TIME ASLEEP)
                                                html.Div(id="apple-sleep-summary", className="mb-1"),
                                                # Combined Oura + Apple somnogram
                                                dcc.Graph(
                                                    id="chart-hypnogram",
                                                    config={"displayModeBar": False},
                                                    style={"height": "380px"},
                                                ),
                                                # Oura metric badges
                                                html.Div(id="oura-metrics", className="mt-1 mb-1"),
                                                # Oura donut
                                                dcc.Graph(
                                                    id="chart-oura-donut",
                                                    config={"displayModeBar": False},
                                                    style={"height": "200px"},
                                                ),
                                            ]
                                        ),
                                    ],
                                    className="shadow-sm h-100",
                                ),
                                md=7,
                                className="mb-3",
                            ),

                            # Chart 3 — Room conditions
                            dbc.Col(
                                dbc.Card(
                                    [
                                        dbc.CardHeader(
                                            html.H6("Room Conditions", className="mb-0 fw-bold")
                                        ),
                                        dbc.CardBody(
                                            dcc.Graph(
                                                id="chart-room",
                                                config={"displayModeBar": False},
                                                style={"height": "450px"},
                                            )
                                        ),
                                    ],
                                    className="shadow-sm h-100",
                                ),
                                md=5,
                                className="mb-3",
                            ),
                        ],
                    ),
                ],
                fluid=True,
            ),

            # Hidden store for selected date
            dcc.Store(id="selected-date", data=None),
        ]
    )
