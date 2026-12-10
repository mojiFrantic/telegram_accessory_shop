import os

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise SystemExit("BOT_TOKEN توی فایل .env تنظیم نشده است")

SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
CARD_NUMBER = os.getenv("CARD_NUMBER", "")
CARD_OWNER = os.getenv("CARD_OWNER", "")
PROXY_URL = os.getenv("PROXY_URL")

MAX_PRICE = 1_000_000_000
MAX_STOCK = 10_000