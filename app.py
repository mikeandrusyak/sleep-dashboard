import logging
import dash
import dash_bootstrap_components as dbc
from flask import Flask
from data_access.models import init_db
from data_access.restore import restore_if_empty
from webhook.apple_health import apple_bp
from collector.scheduler import start_scheduler
from config import DB_PATH, PORT, DEBUG
from dashboard.layout import create_layout
from dashboard.callbacks import register_callbacks

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

restore_if_empty(DB_PATH)
init_db()

server = Flask(__name__)
# Data collection is disabled — uncomment to re-enable:
# server.register_blueprint(apple_bp)

dash_app = dash.Dash(
    __name__,
    server=server,
    url_base_pathname="/",
    external_stylesheets=[dbc.themes.BOOTSTRAP],
    title="Sleep Dashboard",
)
dash_app.layout = create_layout  # called on each page load to pick up new data
register_callbacks(dash_app)

# Keep `app` as an alias so gunicorn / existing references still work
app = server

if __name__ == "__main__":
    # Data collection is disabled — uncomment to re-enable:
    # start_scheduler()
    server.run(host="0.0.0.0", port=PORT, debug=DEBUG)
