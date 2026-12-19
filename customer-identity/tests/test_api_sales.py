import json
from datetime import timedelta
from decimal import Decimal

import pytest

from api.clock import now_ist
from api.db_models import GoldenProfileModel, SaleModel
from api.extensions import db
from tests.api_helpers import golden_id_of, ingest, link_of


def _recent(days=3):
    return (now_ist() - timedelta(days=days)).isoformat()


def _sale(**changes):
    row = {"source_system": "pos", "source_id": "P1", "category": "Apparel",
           "amount": 100, "sold_at": _recent()}
    row.update(changes)
    return row


def _post_sales(client, rows):
    body = "\n".join(row if isinstance(row, str) else json.dumps(row) for row in rows)
    response = client.post("/api/v1/sales", data=body, content_type="application/x-ndjson")
    db.session.commit()
    return response


def test_sales_are_saved_and_the_profile_is_recalculated(api_client):
    ingest(api_client, "pos", [{"id": "P1", "mobile": "9810000001", "name": "Uma Pillai",
                                "postcode": "695001"}])
    response = _post_sales(api_client, [_sale(amount=4500),
                                        _sale(category="Grocery", amount=800)])
    body = response.get_json()
    assert response.status_code == 200
    assert (body["loaded"], body["rejected"], body["profiles_updated"]) == (2, 0, 1)

    profile = db.session.get(GoldenProfileModel, golden_id_of("pos", "P1"))
    assert profile.total_spend_12m == Decimal("5300.00")
    assert profile.visits_12m == 2
    assert profile.favourite_category == "Apparel"


def test_sales_loaded_before_the_records_give_an_automatic_merge(api_client):
    pos_sales = [_sale(source_id="P1", amount=3000)]
    ecom_sales = [_sale(source_system="ecom", source_id="E1", amount=3000),
                  _sale(source_system="ecom", source_id="E1", category="Grocery", amount=4000)]
    body = _post_sales(api_client, pos_sales + ecom_sales).get_json()
    assert (body["loaded"], body["profiles_updated"]) == (3, 0)     # no records yet

    ingest(api_client, "pos", [{"id": "P1", "mobile": "9810000001", "name": "Priya Menon",
                                "postcode": "682020", "address_line": "5 Park Lane"}])
    ingest(api_client, "ecom", [{"account_id": "E1", "phone": "9820000002",
                                 "email": "priya@mail.com", "name": "Priya Menon",
                                 "postcode": "682020", "address_line": "5 Park Lane",
                                 "email_verified": True}])
    assert GoldenProfileModel.query.count() == 1                    # 0.5 + 0.3 + 0.2 * 0.6
    assert link_of("ecom", "E1").match_rule == "probabilistic"
    assert link_of("ecom", "E1").score == Decimal("0.920")


@pytest.mark.parametrize("changes, reason", [
    ({"source_system": "web"}, "unknown source_system"),
    ({"category": ""}, "invalid category"),
    ({"amount": -5}, "invalid amount"),
    ({"amount": True}, "invalid amount"),
    ({"sold_at": "last tuesday"}, "invalid sold_at"),
    ({"sold_at": (now_ist() + timedelta(days=2)).isoformat()}, "sold_at is in the future"),
])
def test_invalid_sales_are_rejected_with_a_reason(api_client, changes, reason):
    body = _post_sales(api_client, [_sale(**changes)]).get_json()
    assert (body["loaded"], body["rejected"]) == (0, 1)
    assert body["reasons"][0]["reason"] == reason
    assert SaleModel.query.count() == 0


def test_the_same_sale_twice_is_rejected_as_a_duplicate(api_client):
    row = _sale()
    assert _post_sales(api_client, [row]).get_json()["loaded"] == 1
    body = _post_sales(api_client, [row]).get_json()
    assert (body["loaded"], body["rejected"]) == (0, 1)
    assert body["reasons"][0]["reason"] == "duplicate sale"
    assert SaleModel.query.count() == 1


def test_a_line_that_is_not_json_is_reported(api_client):
    body = _post_sales(api_client, ["this is not json"]).get_json()
    assert (body["loaded"], body["rejected"]) == (0, 1)