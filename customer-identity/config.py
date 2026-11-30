import os
from dotenv import load_dotenv

load_dotenv()  # reads secrets from .env

# --- TDD Section 19: defaults ---
MATCH_AUTO_THRESHOLD = 0.90       # R-03
MATCH_REVIEW_THRESHOLD = 0.70     # R-03
NAME_SIM_MIN = 0.85               # candidate filter in algorithm 1
REVIEW_AUTO_CLOSE_DAYS = 30       # review queue timeout
MIN_MARKETING_AGE = 18            # R-07
DEFAULT_COUNTRY_CODE = "+91"      # R-01

# --- Secrets (from .env, never hardcoded) ---
DATABASE_URL = os.getenv("DATABASE_URL")
API_KEY = os.getenv("API_KEY")