
import os
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# Customer matching configuration
MATCH_AUTO_THRESHOLD = float(
    os.getenv("MATCH_AUTO_THRESHOLD", 0.90)
)

MATCH_REVIEW_THRESHOLD = float(
    os.getenv("MATCH_REVIEW_THRESHOLD", 0.70)
)

NAME_SIM_MIN = float(
    os.getenv("NAME_SIM_MIN", 0.85)
)

# Duplicate review configuration
REVIEW_AUTO_CLOSE_DAYS = int(
    os.getenv("REVIEW_AUTO_CLOSE_DAYS", 30)
)

# Marketing configuration
MIN_MARKETING_AGE = int(
    os.getenv("MIN_MARKETING_AGE", 18)
)

# Phone number configuration
DEFAULT_COUNTRY_CODE = os.getenv(
    "DEFAULT_COUNTRY_CODE", "+91"
)


# Validate configuration values
if not 0 <= MATCH_REVIEW_THRESHOLD <= MATCH_AUTO_THRESHOLD <= 1:
    raise ValueError("Invalid matching thresholds")

if not 0 <= NAME_SIM_MIN <= 1:
    raise ValueError("NAME_SIM_MIN must be between 0 and 1")

if REVIEW_AUTO_CLOSE_DAYS < 0:
    raise ValueError("REVIEW_AUTO_CLOSE_DAYS cannot be negative")

if MIN_MARKETING_AGE < 0:
    raise ValueError("MIN_MARKETING_AGE cannot be negative")

if not DEFAULT_COUNTRY_CODE.startswith("+"):
    raise ValueError("DEFAULT_COUNTRY_CODE must start with +")
