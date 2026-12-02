"""Application settings. Defaults follow RET-CP-04-TDD section 19."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

# Matching (R-03, algorithm 1)
MATCH_AUTO_THRESHOLD = float(os.getenv("MATCH_AUTO_THRESHOLD", "0.90"))
MATCH_REVIEW_THRESHOLD = float(os.getenv("MATCH_REVIEW_THRESHOLD", "0.70"))
NAME_SIM_MIN = float(os.getenv("NAME_SIM_MIN", "0.85"))

# Review queue timeout
REVIEW_AUTO_CLOSE_DAYS = int(os.getenv("REVIEW_AUTO_CLOSE_DAYS", "30"))

# Marketing eligibility (R-07)
MIN_MARKETING_AGE = int(os.getenv("MIN_MARKETING_AGE", "18"))

# Mobile normalisation (R-01)
DEFAULT_COUNTRY_CODE = os.getenv("DEFAULT_COUNTRY_CODE", "+91")

# Secrets: no default in code, set in .env
DATABASE_URL = os.getenv("DATABASE_URL")

# Fail early on unsafe values
if not 0 <= MATCH_REVIEW_THRESHOLD < MATCH_AUTO_THRESHOLD <= 1:
    raise ValueError("Thresholds must satisfy 0 <= review < auto <= 1")
if MIN_MARKETING_AGE < 18:
    raise ValueError("MIN_MARKETING_AGE cannot be below 18 (R-07)")