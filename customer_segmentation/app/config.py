"""Config classes. Everything secret or environment-specific comes from .env."""
import os

from dotenv import load_dotenv

load_dotenv()


def _float(name: str, default: float) -> float:
    return float(os.getenv(name, default))


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5001").split(",")]

    # Business settings (TDD section 19)
    MATCH_AUTO_THRESHOLD = _float("MATCH_AUTO_THRESHOLD", 0.90)
    MATCH_REVIEW_THRESHOLD = _float("MATCH_REVIEW_THRESHOLD", 0.70)
    NAME_SIM_MIN = _float("NAME_SIM_MIN", 0.85)
    REVIEW_AUTO_CLOSE_DAYS = int(os.getenv("REVIEW_AUTO_CLOSE_DAYS", 30))
    MIN_MARKETING_AGE = int(os.getenv("MIN_MARKETING_AGE", 18))
    DEFAULT_COUNTRY_CODE = os.getenv("DEFAULT_COUNTRY_CODE", "+91")


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"         # in-memory, fast tests


class ProductionConfig(Config):
    DEBUG = False


CONFIG = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
