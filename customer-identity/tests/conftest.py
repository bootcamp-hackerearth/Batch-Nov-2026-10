import config
import pytest
from sqlalchemy.engine import make_url

from api import create_app
from api.extensions import db
from api.settings import TestingConfig


# API-level tests use a separate MySQL test database (TEST_DATABASE_URL in .env)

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