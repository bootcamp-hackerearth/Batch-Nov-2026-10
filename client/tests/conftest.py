import pytest

from ui import create_app


@pytest.fixture
def client():
    app = create_app({"SECRET_KEY": "test-key", "TESTING": True,
                      "API_BASE_URL": "http://api.test:5000"})
    return app.test_client()