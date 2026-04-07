import os
from dotenv import load_dotenv

load_dotenv()

OURA_TOKEN = os.getenv("OURA_TOKEN", "")
THINGSPEAK_CHANNEL_ID = os.getenv("THINGSPEAK_CHANNEL_ID", "")
THINGSPEAK_READ_KEY = os.getenv("THINGSPEAK_READ_KEY", "")
APPLE_WEBHOOK_SECRET = os.getenv("APPLE_WEBHOOK_SECRET", "")

DB_PATH = os.getenv("DB_PATH", "/home/data/sleep.db")
PORT = int(os.getenv("PORT", 8050))
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
