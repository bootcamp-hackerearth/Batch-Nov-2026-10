from datetime import date, datetime
from uuid import uuid4

import pytest

from models import GoldenProfile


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