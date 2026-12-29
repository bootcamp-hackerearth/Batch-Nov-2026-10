import pytest

from api import create_app
from api.settings import TestingConfig


def test_unknown_url_returns_json_404(app):
    response = app.test_client().get("/api/v1/nothing-here")
    assert response.status_code == 404
    assert response.get_json() == {"error": "Not Found"}


def test_wrong_method_returns_json_405(app):
    response = app.test_client().get("/api/v1/ingest/pos")
    assert response.status_code == 405
    assert response.get_json() == {"error": "Method Not Allowed"}


def test_unexpected_error_returns_json_500():
    if not TestingConfig.SQLALCHEMY_DATABASE_URI:
        pytest.skip("TEST_DATABASE_URL is not set")

    class LiveErrorConfig(TestingConfig):
        TESTING = False                       # behave like a real server

    app = create_app(LiveErrorConfig)

    @app.get("/boom")
    def boom():
        raise RuntimeError("boom")

    response = app.test_client().get("/boom")
    assert response.status_code == 500
    assert response.get_json() == {"error": "internal server error"}