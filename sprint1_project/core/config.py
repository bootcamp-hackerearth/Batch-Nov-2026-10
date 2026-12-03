"""Settings (defaults from TDD section 19). Secrets belong in .env, never here."""
import os

MATCH_AUTO_THRESHOLD = 0.90
MATCH_REVIEW_THRESHOLD = 0.70
NAME_SIM_MIN = 0.85
REVIEW_AUTO_CLOSE_DAYS = 30
MIN_MARKETING_AGE = 18
DEFAULT_COUNTRY_CODE = "+91"

CONSENT_PURPOSES = ["marketing_email", "marketing_sms", "marketing_whatsapp", "analytics"]
CHANNELS = ["email", "sms", "whatsapp"]
STORE_PATH = os.getenv("RET_STORE_PATH", "data/store.json")
