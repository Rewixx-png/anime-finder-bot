import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is not set in .env")

TRACE_MOE_KEY = os.getenv("TRACE_MOE_KEY", None)
TRACE_API_URL = "https://api.trace.moe/search"
ANILIST_API_URL = "https://graphql.anilist.co"

TEMP_DIR = "temp"

if not os.path.exists(TEMP_DIR):
    os.makedirs(TEMP_DIR)
