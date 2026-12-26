import sqlite3

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app import create_app
from app.extensions import db


@event.listens_for(Engine, "connect")
def turn_on_foreign_keys(dbapi_connection, connection_record):
    # SQLite ignores foreign keys unless switched on (MySQL enforces them by default)
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


@pytest.fixture
def app():
    # a fresh app + fresh empty temporary database for EVERY test, thrown away afterwards
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    # the "fake Postman" that sends requests straight into the app
    return app.test_client()


# note: conftest.py = shared setup that pytest loads automatically for every test file.
# Tests only have to name "app" or "client" as a parameter to receive them.