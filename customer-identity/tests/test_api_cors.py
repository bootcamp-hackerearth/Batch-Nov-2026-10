import pytest

from api import create_app
from api.settings import TestingConfig


class CorsConfig(TestingConfig):
    CORS_ORIGINS = ["http://127.0.0.1:5001", "http://localhost:5001"]


@pytest.fixture
def cors_client():
    if not TestingConfig.SQLALCHEMY_DATABASE_URI:
        pytest.skip("TEST_DATABASE_URL is not set")
    return create_app(CorsConfig).test_client()


def test_preflight_from_the_client_is_allowed(cors_client):
    response = cors_client.options("/api/v1/ingest/pos", headers={
        "Origin": "http://127.0.0.1:5001",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type"})
    assert response.headers.get("Access-Control-Allow-Origin") == "http://127.0.0.1:5001"
    assert "POST" in response.headers.get("Access-Control-Allow-Methods", "")


def test_another_origin_is_not_allowed(cors_client):
    response = cors_client.get("/api/v1/health", headers={"Origin": "http://evil.example"})
    assert "Access-Control-Allow-Origin" not in response.headers