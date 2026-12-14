from datetime import date, datetime
from uuid import uuid4

import pytest

from models import GoldenProfile


import config
from sqlalchemy.engine import make_url

from api import create_app
from api.extensions import db
from api.settings import TestingConfig


@pytest.fixture
def now():
    return datetime(2026, 12, 2, 10, 0)


@pytest.fixture
def make_profile():
    def _make(name="ASHA NAIR", spend=12000, category="Apparel"):
        return GoldenProfile(uuid4(), None, None, name, date(2025, 1, 1),
                             date(2026, 11, 1), spend, 5, category)
    return _make


@pytest.fixture
def big_spender_rule():
    return {"all": [
        {"field": "total_spend_12m", "op": ">=", "value": 10000},
        {"field": "consent.marketing_email", "op": "=", "value": True},
    ]}



# ---------- API-level tests (W5D3): they use a separate MySQL test database ----------

@pytest.fixture(scope="session")
def app():
    test_url = TestingConfig.SQLALCHEMY_DATABASE_URI
    if not test_url:
        pytest.skip("TEST_DATABASE_URL is not set in .env, so the API tests are skipped")
    database_name = make_url(test_url).database or ""
    if test_url == config.DATABASE_URL or not database_name.endswith("_test"):
        pytest.exit("TEST_DATABASE_URL must be a different database whose name ends "
                    "with _test. Stopping so the real database is never wiped.", returncode=2)
    flask_app = create_app(TestingConfig)
    with flask_app.app_context():
        db.drop_all()
        db.create_all()
    yield flask_app
    with flask_app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def api_client(app):
    with app.app_context():
        for table in reversed(db.metadata.sorted_tables):     # children before parents
            db.session.execute(table.delete())
        db.session.commit()
        yield app.test_client()
        db.session.remove()