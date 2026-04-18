import logging
import dash
import dash_bootstrap_components as dbc
from flask import Flask
from db.models import init_db
from webhook.apple_health import apple_bp
from api.endpoints import api_bp
from flask import render_template
from collector.scheduler import start_scheduler
from config import PORT, DEBUG
from dashboard.layout import create_layout
from dashboard.callbacks import register_callbacks

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

init_db()

server = Flask(__name__)
server.register_blueprint(apple_bp)
server.register_blueprint(api_bp)

@server.route("/")
def index():
    return render_template("index.html")

dash_app = dash.Dash(
    __name__,
    server=server,
    url_base_pathname="/dash/",
    external_stylesheets=[dbc.themes.BOOTSTRAP],
    title="Sleep Dashboard (Legacy)",
)
dash_app.layout = create_layout  # called on each page load to pick up new data
register_callbacks(dash_app)

# Keep `app` as an alias so gunicorn / existing references still work
app = server

if __name__ == "__main__":
    start_scheduler()
    server.run(host="0.0.0.0", port=PORT, debug=DEBUG)
