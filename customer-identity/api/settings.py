import os

import config


class BaseConfig:
    SQLALCHEMY_DATABASE_URI = config.DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")   # moved to .env properly on W5D5
    EXPORT_DIR = os.getenv("EXPORT_DIR", os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exports"))


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    # tests must never use the real database, so there is no fallback here
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL")