from datetime import timedelta

from api.clock import now_ist
from api.db_models import SegmentMemberModel, SegmentModel
from api.extensions import db
from api.services.refresh_service import refresh_due
from tests.api_helpers import add_sales, ingest

RULE = {"all": [{"field": "total_spend_12m", "op": ">=", "value": 10000}]}


def _customer(client, number, spend):
    source_id = f"R{number}"
    add_sales("pos", source_id, [("Apparel", spend)])      # sales first, so the profile has them
    ingest(client, "pos", [{"id": source_id, "mobile": f"98000000{number:02d}",
                            "name": f"Customer {number}", "postcode": f"8000{number:02d}"}])


def _create_segment(client):
    response = client.post("/api/v1/segments", json={"name": "Big spenders", "rule_json": RULE})
    return response.get_json()["segment_id"]


def test_refresh_skips_a_segment_refreshed_after_the_last_0300(api_client):
    _customer(api_client, 1, 12000)
    segment_id = _create_segment(api_client)
    _customer(api_client, 2, 15000)                        # qualifies, but the segment is fresh
    assert refresh_due(now_ist()) == []
    assert SegmentMemberModel.query.filter_by(segment_id=segment_id).count() == 1


def test_refresh_rebuilds_membership_of_a_due_segment(api_client):
    _customer(api_client, 1, 12000)
    segment_id = _create_segment(api_client)
    _customer(api_client, 2, 15000)
    db.session.get(SegmentModel, segment_id).last_refreshed = now_ist() - timedelta(days=2)
    db.session.commit()

    results = refresh_due(now_ist())
    assert [item["member_count"] for item in results] == [2]
    assert SegmentMemberModel.query.filter_by(segment_id=segment_id).count() == 2
    assert db.session.get(SegmentModel, segment_id).member_count == 2
    assert refresh_due(now_ist()) == []                    # a second run does nothing