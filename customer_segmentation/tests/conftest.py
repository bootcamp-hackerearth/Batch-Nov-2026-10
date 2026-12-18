import json
from pathlib import Path

import pytest

from app import create_app
from app.extensions import db

SAMPLE = json.loads((Path(__file__).parent.parent / "data" / "sample_data.json").read_text(encoding="utf-8"))
API = "/api/v1"


@pytest.fixture
def app():
    """A fresh app with an empty in-memory database for every test."""
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def seeded(client):
    """The three sample sources ingested: Priya x3 (merged), Rahul x2 (review), Anita (under 18)."""
    for source in ("pos", "ecommerce", "loyalty"):
        resp = client.post(f"{API}/ingest/{source}", json={"records": SAMPLE[source]})
        assert resp.status_code == 201, resp.get_json()
    return client


def profile_id(client, name):
    items = client.get(f"{API}/golden").get_json()["items"]
    return next(p["golden_id"] for p in items if p["name"] == name)
