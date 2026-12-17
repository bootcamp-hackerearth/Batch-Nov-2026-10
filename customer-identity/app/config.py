import os
from dotenv import load_dotenv

# reads .env so 
load_dotenv()


def get_cors_origins():
    raw = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    CORS_ORIGINS = get_cors_origins()

    # matching rules
    MATCH_AUTO_THRESHOLD = 0.90
    MATCH_REVIEW_THRESHOLD = 0.70
    NAME_SIM_MIN = 0.85
    DEFAULT_COUNTRY_CODE = "+91"


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    CORS_ORIGINS = ["http://localhost:3000"]


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
}

# config classes = settings for each "mode" of the app