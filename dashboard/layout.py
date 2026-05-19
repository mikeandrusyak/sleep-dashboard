"""Dash application layout for the Sleep Dashboard."""
import dash_bootstrap_components as dbc
from dash import dcc, html

_HINT_STYLE = {
    "fontSize": "0.72rem",
    "fontWeight": "600",
    "color": "#1a3a6b",
    "backgroundColor": "#eef3ff",
    "border": "1px solid #b8cdf8",
    "borderRadius": "4px",
    "padding": "2px 8px",
    "display": "inline-block",
    "marginTop": "3px",
}

# Колірна палітра (відповідає D3 версії)
OURA_COLOR = "#4A90D9"   # blue
APPLE_COLOR = "#E87AA0"  # pink

STAGE_COLORS = {
    "Deep":  "#1565C0",
    "REM":   "#7E57C2",
    "Light": "#42A5F5",
    "Awake": "#BDBDBD",
}

def create_layout() -> html.Div:
    return html.Div(
        [
            # ── Header & User Toggle ────────────────────────────────────────
            dbc.Navbar(
                dbc.Container(
                    [
                        html.A(
                            dbc.Row(
                                [
                                    dbc.Col(html.Span("🌙", style={"fontSize": "1.5rem"})),
                                    dbc.Col(dbc.NavbarBrand("Sleep Dashboard", className="ms-2 fw-bold")),
                                ],
                                align="center",
                                className="g-0",
                            ),
                            href="/",
                            style={"textDecoration": "none"},
                        ),
                        dbc.Nav(
                            [
                                html.Div([
                                    dbc.Label("Active User:", className="text-white-50 small me-2 mb-0"),
                                    dbc.RadioItems(
                                        id="user-toggle",
                                        options=[
                                            {"label": "Mykhailo (Oura)", "value": "mykhailo"},
                                            {"label": "Kateryna (Apple)", "value": "kateryna"},
                                        ],
                                        value="mykhailo",
                                        inline=True,
                                        className="text-white small fw-bold",
                                        input_class_name="btn-check",
                                        label_class_name="btn btn-outline-info btn-sm ms-1",
                                        label_checked_class_name="active",
                                    ),
                                ], className="d-flex align-items-center")
                            ],
                            className="ms-auto",
                            navbar=True,
                        ),
                    ],
                    fluid=True,
                ),
                color="dark",
                dark=True,
                className="mb-4 shadow-sm",
            ),

            dbc.Container(
                [
                    # ── Row 1: 30-Day Overview & Correlation Matrix ──────────────
                    dbc.Row(
                        [
                            dbc.Col(
                                dbc.Card(
                                    [
                                        dbc.CardHeader(
                                            html.Div(
                                                [
                                                    html.Div([
                                                        html.H6("30-Day Sleep Duration", id="overview-title", className="mb-0 fw-bold"),
                                                        html.Span("👆 Click a bar to explore that night", style=_HINT_STYLE),
                                                    ]),
                                                    html.Div(
                                                        [
                                                            html.Div([
                                                                html.Span("Avg:", className="text-muted small me-1"),
                                                                html.Span("--", id="stat-avg-duration", className="fw-bold text-primary small"),
                                                            ]),
                                                            html.Span("--", id="stat-avg-hr", className="d-none"),
                                                            html.Span("--", id="stat-avg-score", className="d-none"),
                                                            html.Span(id="stat-score-label", className="d-none"),
                                                        ],
                                                        className="d-flex align-items-center",
                                                    ),
                                                ],
                                                className="d-flex justify-content-between align-items-center",
                                            )
                                        ),
                                        dbc.CardBody(
                                            dcc.Graph(
                                                id="chart-monthly-bars",
                                                config={"displayModeBar": False},
                                                style={"height": "280px"},
                                            )
                                        ),
                                    ],
                                    className="shadow-sm h-100",
                                ),
                                lg=7,
                                className="mb-4",
                            ),
                            dbc.Col(
                                dbc.Card(
                                    [
                                        dbc.CardHeader([
                                            html.Div(
                                                [
                                                    html.H6("Environment ↔ Sleep Correlation Matrix", className="mb-0 fw-bold"),
                                                    html.Span("Pearson r", className="text-muted small"),
                                                ],
                                                className="d-flex justify-content-between align-items-center mb-1",
                                            ),
                                            html.Span(
                                                "🔵 Negative (blue) = lower levels → better sleep  ·  🔴 Positive (red) = higher levels → better sleep",
                                                style=_HINT_STYLE,
                                            ),
                                        ]),
                                        dbc.CardBody(
                                            dcc.Graph(
                                                id="chart-corr-heatmap",
                                                config={"displayModeBar": False},
                                                style={"height": "280px"},
                                            )
                                        ),
                                    ],
                                    className="shadow-sm h-100",
                                ),
                                lg=5,
                                className="mb-4",
                            ),
                        ],
                        className="g-4",
                    ),

                    # ── Row 2: Nightly Timeline (The Big Sync Graph) ─────────────
                    dbc.Row(
                        [
                            dbc.Col(
                                dbc.Card(
                                    [
                                        dbc.CardHeader(
                                            dbc.Row([
                                                dbc.Col([
                                                    html.H6("Nightly Timeline (Click bar above)", id="detail-title", className="mb-0 fw-bold"),
                                                    html.Span("🔍 Drag to zoom · Double-click to reset", style=_HINT_STYLE),
                                                ], width="auto"),
                                                dbc.Col(html.Div(id="night-badges"), className="text-end"),
                                            ], align="start", className="g-0")
                                        ),
                                        dbc.CardBody(
                                            dcc.Graph(
                                                id="chart-nightly-detail",
                                                config={"displayModeBar": False},
                                                style={"height": "550px"},
                                            )
                                        ),
                                    ],
                                    className="shadow-sm",
                                ),
                                width=12,
                                className="mb-4",
                            ),
                        ]
                    ),

                ],
                fluid=True,
                className="px-4 pb-4"
            ),

            # Hidden store for selected date
            dcc.Store(id="selected-date-store", data=None),
        ]
    )
