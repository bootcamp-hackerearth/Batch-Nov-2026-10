import os

MATCH_AUTO_THRESHOLD = float(os.getenv("MATCH_AUTO_THRESHOLD", "0.90"))
MATCH_REVIEW_THRESHOLD = float(os.getenv("MATCH_REVIEW_THRESHOLD", "0.70"))
NAME_SIM_MIN = float(os.getenv("NAME_SIM_MIN", "0.85"))
REVIEW_AUTO_CLOSE_DAYS = int(os.getenv("REVIEW_AUTO_CLOSE_DAYS", "30"))
MIN_MARKETING_AGE = int(os.getenv("MIN_MARKETING_AGE", "18"))
DEFAULT_COUNTRY_CODE = os.getenv("DEFAULT_COUNTRY_CODE", "+91")

DATABASE_URL = os.getenv("DATABASE_URL") or None
MARKETING_API_KEY = os.getenv("MARKETING_API_KEY") or None

if __name__ == "__main__":
    for k, v in [
        ("MATCH_AUTO_THRESHOLD", MATCH_AUTO_THRESHOLD),
        ("MATCH_REVIEW_THRESHOLD", MATCH_REVIEW_THRESHOLD),
        ("NAME_SIM_MIN", NAME_SIM_MIN),
        ("REVIEW_AUTO_CLOSE_DAYS", REVIEW_AUTO_CLOSE_DAYS),
        ("MIN_MARKETING_AGE", MIN_MARKETING_AGE),
        ("DEFAULT_COUNTRY_CODE", DEFAULT_COUNTRY_CODE),
    ]:
        print(f"{k} = {v!r} ({type(v).__name__})")
    print("DATABASE_URL set:", bool(DATABASE_URL))
    print("MARKETING_API_KEY set:", bool(MARKETING_API_KEY))