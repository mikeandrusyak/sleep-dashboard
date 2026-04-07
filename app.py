import logging
from flask import Flask
from db.models import init_db
from webhook.apple_health import apple_bp
from collector.scheduler import start_scheduler
from config import PORT, DEBUG

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

init_db()

app = Flask(__name__)
app.register_blueprint(apple_bp)

if __name__ == "__main__":
    start_scheduler()
    app.run(host="0.0.0.0", port=PORT, debug=DEBUG)
