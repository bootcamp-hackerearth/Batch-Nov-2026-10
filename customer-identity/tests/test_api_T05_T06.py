from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from api.clock import now_ist
from api.db_models import (GoldenProfileModel, IdentityLinkModel, MergeAuditModel,
                           SegmentModel)
from api.extensions import db
from api.services.refresh_service import refresh_due
from tests.api_helpers import (add_consents_directly, add_sales, create_segment, golden_id_of,
                         ingest, member_ids)

CONSENT_RULE = {"all": [{"field": "consent.marketing_email", "op": "=", "value": True}]}


def _golden_profile_with_three_links(client):
    """pos P1 + ecom E1 (same verified email) + loyalty L1 (same mobile) = one profile."""
    add_sales("pos", "P1", [("Apparel", 4500)])
    add_sales("ecom", "E1", [("Apparel", 6200)])
    ingest(client, "pos", [{"id": "P1", "mobile": "9810000001", "email": "uma@mail.com",
                            "name": "Uma Pillai", "postcode": "695001",
                            "email_verified": True}])
    ingest(client, "ecom", [{"account_id": "E1", "phone": "9820000002",
                             "email": "uma@mail.com", "name": "Uma P",
                             "postcode": "695099", "email_verified": True}])
    ingest(client, "loyalty", [{"member_id": "L1", "mobile": "9810000001",
                                "postcode": "695001"}])
    return golden_id_of("pos", "P1")


def _customer(client, source_id="P1"):
    ingest(client, "pos", [{"id": source_id, "mobile": "9810000001", "name": "Uma Pillai",
                            "postcode": "695001"}])
    return golden_id_of("pos", source_id)


def _withdraw_marketing_email(client, golden_id):
    response = client.put(f"/api/v1/consent/{golden_id}",
                          json={"purpose": "marketing_email", "granted": False,
                                "source": "app"})
    db.session.commit()
    return response


# ---------- T-05: unmerge ----------

def test_t05_unmerge_splits_one_record_off(api_client):
    golden_id = _golden_profile_with_three_links(api_client)
    assert GoldenProfileModel.query.count() == 1
    assert IdentityLinkModel.query.filter_by(golden_id=golden_id).count() == 3

    response = api_client.post(f"/api/v1/golden/{golden_id}/unmerge",
                               json={"source_system": "ecom", "source_id": "E1",
                                     "reason": "different person"})
    db.session.commit()
    assert response.status_code == 200
    new_id = response.get_json()["new_golden_id"]
    assert new_id == golden_id_of("ecom", "E1") != golden_id

    assert GoldenProfileModel.query.count() == 2                 # two golden profiles
    original = db.session.get(GoldenProfileModel, golden_id)
    new = db.session.get(GoldenProfileModel, new_id)
    assert (original.total_spend_12m, original.visits_12m) == (Decimal("4500.00"), 1)
    assert (new.total_spend_12m, new.visits_12m) == (Decimal("6200.00"), 1)   # recalculated

    audits = MergeAuditModel.query.filter_by(golden_id=golden_id, action="unmerge").all()
    assert len(audits) == 1                                      # merge_audit has an unmerge row
    assert audits[0].source_refs == [{"source_system": "ecom", "source_id": "E1"}]


def test_t05_unmerging_the_only_link_returns_422(api_client):
    golden_id = _customer(api_client)
    response = api_client.post(f"/api/v1/golden/{golden_id}/unmerge",
                               json={"source_system": "pos", "source_id": "P1"})
    assert response.status_code == 422


def test_t05_unmerge_of_an_unknown_profile_returns_404(api_client):
    response = api_client.post(f"/api/v1/golden/{uuid4()}/unmerge",
                               json={"source_system": "pos", "source_id": "P1"})
    assert response.status_code == 404


# ---------- T-06: consent removal ----------

def test_t06_withdrawal_removes_customer_from_segment_at_once(api_client):
    golden_id = _customer(api_client)
    add_consents_directly([golden_id], "marketing_email", True)
    segment_id = create_segment(api_client, CONSENT_RULE)
    assert golden_id in member_ids(segment_id)

    assert _withdraw_marketing_email(api_client, golden_id).status_code == 200
    assert golden_id not in member_ids(segment_id)               # removed straight away
    assert db.session.get(SegmentModel, segment_id).member_count == 0


def test_t06_nightly_refresh_removes_a_withdrawn_customer_within_24_hours(api_client):
    golden_id = _customer(api_client)
    add_consents_directly([golden_id], "marketing_email", True)
    segment_id = create_segment(api_client, CONSENT_RULE)
    assert golden_id in member_ids(segment_id)

    # withdrawal saved directly, so the instant removal is skipped: only the refresh can fix it
    add_consents_directly([golden_id], "marketing_email", False, "app")
    assert golden_id in member_ids(segment_id)

    refresh_due(now_ist() + timedelta(hours=24))                 # the test clock moves 24 hours on
    assert golden_id not in member_ids(segment_id)


def test_t06_analytics_withdrawal_keeps_the_customer_in_the_segment(api_client):
    golden_id = _customer(api_client)
    add_consents_directly([golden_id], "marketing_email", True)
    segment_id = create_segment(api_client, CONSENT_RULE)

    response = api_client.put(f"/api/v1/consent/{golden_id}",
                              json={"purpose": "analytics", "granted": False, "source": "web"})
    db.session.commit()
    assert response.status_code == 200
    assert golden_id in member_ids(segment_id)