from pathlib import Path

import pytest

from app import create_app
from app.config import DevelopmentConfig, missing_settings

ROOT = Path(__file__).resolve().parents[1]


def test_missing_secret_key_is_reported():
    config = {"SECRET_KEY": None, "SQLALCHEMY_DATABASE_URI": "mysql+pymysql://x"}
    assert missing_settings(config) == ["SECRET_KEY"]


def test_missing_database_url_is_reported():
    config = {"SECRET_KEY": "k", "SQLALCHEMY_DATABASE_URI": None}
    assert missing_settings(config) == ["DATABASE_URL"]


def test_blank_text_counts_as_missing():
    config = {"SECRET_KEY": "", "SQLALCHEMY_DATABASE_URI": "   "}
    assert missing_settings(config) == ["SECRET_KEY", "DATABASE_URL"]


def test_nothing_missing_when_both_are_set():
    config = {"SECRET_KEY": "k", "SQLALCHEMY_DATABASE_URI": "mysql+pymysql://x"}
    assert missing_settings(config) == []


def test_app_refuses_to_start_without_secret_key(monkeypatch):
    monkeypatch.setattr(DevelopmentConfig, "SECRET_KEY", None)
    monkeypatch.setattr(DevelopmentConfig, "SQLALCHEMY_DATABASE_URI", "mysql+pymysql://u:p@localhost/db")
    with pytest.raises(RuntimeError) as error:
        create_app("development")
    assert "SECRET_KEY" in str(error.value)


def test_app_refuses_to_start_without_database_url(monkeypatch):
    monkeypatch.setattr(DevelopmentConfig, "SECRET_KEY", "some-key")
    monkeypatch.setattr(DevelopmentConfig, "SQLALCHEMY_DATABASE_URI", None)
    with pytest.raises(RuntimeError) as error:
        create_app("development")
    assert "DATABASE_URL" in str(error.value)


def test_testing_mode_needs_no_env_file():
    app = create_app("testing")
    assert app.config["TESTING"] is True
    assert app.config["SECRET_KEY"]


def test_no_secret_or_database_address_is_written_in_config_source():
    source = (ROOT / "app" / "config.py").read_text(encoding="utf-8")
    assert "dev-secret" not in source
    assert "mysql+pymysql://" not in source


def test_env_example_lists_every_setting():
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    for key in ("FLASK_APP=", "FLASK_CONFIG=", "SECRET_KEY=", "DATABASE_URL=", "CORS_ORIGINS="):
        assert key in text
    assert "YOUR_PASSWORD" in text            # a placeholder, never a real password


def test_env_file_is_ignored_by_git():
    lines = [line.strip() for line in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()]
    assert ".env" in lines


# note: tests for the .env settings