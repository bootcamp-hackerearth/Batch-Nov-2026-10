import os
from dotenv import load_dotenv

# reads .env
load_dotenv()

REQUIRED_SETTINGS = {
    "SECRET_KEY": "SECRET_KEY",
    "SQLALCHEMY_DATABASE_URI": "DATABASE_URL",
}


def missing_settings(config):
    missing = []
    for config_name, env_name in REQUIRED_SETTINGS.items():
        value = config.get(config_name)
        if value is None or not str(value).strip():
            missing.append(env_name)
    return missing


def get_cors_origins():
    # turns "a.com,b.com" from .env into a list ["a.com", "b.com"]
    raw = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    CORS_ORIGINS = get_cors_origins()

    MATCH_AUTO_THRESHOLD = 0.90
    MATCH_REVIEW_THRESHOLD = 0.70
    NAME_SIM_MIN = 0.85
    DEFAULT_COUNTRY_CODE = "+91"


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    SECRET_KEY = "testing-only-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    CORS_ORIGINS = ["http://localhost:3000"]


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
}

# note: config classes = settings for each "mode" of the app
# Secrets and the database address are NOT written in this file, They live in .env