import json

from app.database import db
from app.models import (
    GoldenProfile,
    IdentityLink,
    MergeAudit,
    ReviewQueue
)


def ndjson(rows):
    return "\n".join(json.dumps(row) for row in rows)


def create_probable_pair(client):
    """POS-102 and ECOM-202: same postcode, near-identical name -> review."""
    client.post("/api/v1/ingest/pos", data=ndjson([{
        "source_id": "POS-102",
        "name": "Rohan Mehta",
        "mobile": "9811111111",
        "postcode": "560001"
    }]))

    result = client.post("/api/v1/ingest/ecommerce", data=ndjson([{
        "account_id": "ECOM-202",
        "name": "Rohan Mehtaa",
        "mobile": "9822222222",
        "postcode": "560001"
    }])).get_json()

    assert result["review_required"] == 1

    return ReviewQueue.query.filter_by(status="open").one()


def test_merge_decision_links_recalculates_and_audits(app, client):
    with app.app_context():
        review = create_probable_pair(client)

        existing_link = db.session.get(IdentityLink, ("pos", "POS-102"))
        golden_id = existing_link.golden_id

        assert db.session.get(IdentityLink, ("ecommerce", "ECOM-202")) is None

        response = client.post(
            f"/api/v1/review-queue/{review.id}/decision",
            json={"decision": "merge", "reviewer": "analyst"}
        )

        assert response.status_code == 200
        assert response.get_json()["status"] == "merged"

        # 1. identity link created on the SAME golden profile
        new_link = db.session.get(IdentityLink, ("ecommerce", "ECOM-202"))
        assert new_link is not None
        assert new_link.golden_id == golden_id
        assert new_link.match_rule == "probabilistic"
        assert float(new_link.score) == 0.778

        # 2. still one golden profile, now with two links
        assert GoldenProfile.query.count() == 1
        assert IdentityLink.query.filter_by(golden_id=golden_id).count() == 2

        # 3. golden profile recalculated (latest mobile wins)
        profile = db.session.get(GoldenProfile, golden_id)
        assert profile.mobile == "9822222222"

        # 4. merge audit row written
        audit = MergeAudit.query.filter_by(action="merge").one()
        assert audit.golden_id == golden_id
        assert audit.performed_by == "analyst"
        assert {"source_system": "ecommerce", "source_id": "ECOM-202"} in audit.source_refs

        # 5. review item closed
        db.session.refresh(review)
        assert review.status == "merged"
        assert review.reviewer == "analyst"


def test_keep_separate_creates_own_golden_profile(app, client):
    with app.app_context():
        review = create_probable_pair(client)

        assert GoldenProfile.query.count() == 1

        response = client.post(
            f"/api/v1/review-queue/{review.id}/decision",
            json={"decision": "keep_separate", "reviewer": "analyst"}
        )

        assert response.status_code == 200
        assert response.get_json()["status"] == "kept_separate"

        pos_link = db.session.get(IdentityLink, ("pos", "POS-102"))
        ecom_link = db.session.get(IdentityLink, ("ecommerce", "ECOM-202"))

        assert ecom_link is not None
        assert ecom_link.golden_id != pos_link.golden_id
        assert GoldenProfile.query.count() == 2
        assert MergeAudit.query.count() == 0


def test_merge_is_rejected_if_new_record_already_linked_elsewhere(app, client):
    with app.app_context():
        review = create_probable_pair(client)

        # someone separately gives ECOM-202 its own profile first
        client.post(
            f"/api/v1/review-queue/{review.id}/decision",
            json={"decision": "keep_separate", "reviewer": "analyst"}
        )

        # a second, hand-made open item pointing at the same pair
        second = ReviewQueue(
            pair=review.pair,
            score=0.778,
            fields=review.fields,
            status="open"
        )
        db.session.add(second)
        db.session.commit()

        response = client.post(
            f"/api/v1/review-queue/{second.id}/decision",
            json={"decision": "merge", "reviewer": "analyst"}
        )

        assert response.status_code == 409
        assert MergeAudit.query.count() == 0

        db.session.refresh(second)
        assert second.status == "open"


def test_decision_validation_still_works(app, client):
    with app.app_context():
        review = create_probable_pair(client)

        bad = client.post(
            f"/api/v1/review-queue/{review.id}/decision",
            json={"decision": "maybe", "reviewer": "analyst"}
        )
        assert bad.status_code == 400

        no_reviewer = client.post(
            f"/api/v1/review-queue/{review.id}/decision",
            json={"decision": "merge"}
        )
        assert no_reviewer.status_code == 400

        missing = client.post(
            "/api/v1/review-queue/does-not-exist/decision",
            json={"decision": "merge", "reviewer": "analyst"}
        )
        assert missing.status_code == 404