import uuid

from app.database import db
from app.models import (
    GoldenProfile,
    SourceRecord,
    IdentityLink,
    Consent,
    Segment
)


def create_profile(golden_id, name, age):
    profile = GoldenProfile(
        golden_id=golden_id,
        name=name,
        age=age,
        mobile="9876543210",
        email=f"{name.lower().replace(' ', '')}@example.com",
        total_spend_12m=10000,
        visits_12m=5,
        favourite_category="Electronics"
    )

    db.session.add(profile)
    return profile


def create_consent(golden_id, purpose, granted, source="web"):
    consent = Consent(
        golden_id=golden_id,
        purpose=purpose,
        granted=granted,
        source=source
    )

    db.session.add(consent)


def test_unmerge_customer(app, client):
    with app.app_context():
        golden_id = str(uuid.uuid4())

        create_profile(golden_id, "Ashwin Kumar", 24)

        db.session.add_all([
            SourceRecord(
                source_system="pos",
                source_id="POS101",
                mobile_norm="9876543210"
            ),
            SourceRecord(
                source_system="ecommerce",
                source_id="WEB101",
                mobile_norm="9876543210"
            )
        ])

        db.session.add_all([
            IdentityLink(
                golden_id=golden_id,
                source_system="pos",
                source_id="POS101",
                match_rule="deterministic",
                score=1.0
            ),
            IdentityLink(
                golden_id=golden_id,
                source_system="ecommerce",
                source_id="WEB101",
                match_rule="probabilistic",
                score=0.85
            )
        ])

        db.session.commit()

        response = client.post(
            f"/api/v1/golden/{golden_id}/unmerge",
            json={
                "source_system": "ecommerce",
                "source_id": "WEB101",
                "reason": "Records belong to different customers"
            }
        )

        assert response.status_code == 200
        assert "new_golden_id" in response.get_json()

        remaining_links = IdentityLink.query.filter_by(
            golden_id=golden_id
        ).all()

        assert len(remaining_links) == 1
        assert remaining_links[0].source_id == "POS101"


def test_consent_withdrawal(app, client):
    with app.app_context():
        golden_id = str(uuid.uuid4())

        create_profile(golden_id, "Ashwin Kumar", 24)
        create_consent(
            golden_id,
            "marketing_email",
            True
        )

        db.session.commit()

        response = client.put(
            f"/api/v1/consent/{golden_id}",
            json={
                "purpose": "marketing_email",
                "granted": False,
                "source": "web"
            }
        )

        assert response.status_code == 200

        latest_consent = Consent.query.filter_by(
            golden_id=golden_id,
            purpose="marketing_email"
        ).order_by(
            Consent.changed_at.desc()
        ).first()

        assert latest_consent.granted is False


def test_export_excludes_withdrawn_consent(app, client):
    with app.app_context():
        golden_id = str(uuid.uuid4())

        create_profile(golden_id, "Ashwin Kumar", 24)

        create_consent(
            golden_id,
            "marketing_email",
            True
        )

        db.session.commit()

        segment = Segment(
            name="High Value Customers",
            rule_json={
                "field": "total_spend_12m",
                "operator": "greater_than",
                "value": 1000
            },
            owner="Ashwin",
            member_count=1
        )

        db.session.add(segment)
        db.session.commit()

        create_consent(
            golden_id,
            "marketing_email",
            False
        )

        db.session.commit()

        response = client.post(
            f"/api/v1/segments/{segment.segment_id}/export",
            json={"channel": "email"}
        )

        assert response.status_code == 422


def test_export_excludes_customers_under_18(app, client):
    with app.app_context():
        adult_id = str(uuid.uuid4())
        minor_id = str(uuid.uuid4())

        create_profile(adult_id, "Adult Customer", 25)
        create_profile(minor_id, "Minor Customer", 16)

        create_consent(
            adult_id,
            "marketing_email",
            True
        )

        create_consent(
            minor_id,
            "marketing_email",
            True
        )

        db.session.commit()

        segment = Segment(
            name="All Customers",
            rule_json={
                "field": "total_spend_12m",
                "operator": "greater_than",
                "value": 0
            },
            owner="Ashwin",
            member_count=2
        )

        db.session.add(segment)
        db.session.commit()

        response = client.post(
            f"/api/v1/segments/{segment.segment_id}/export",
            json={"channel": "email"}
        )

        assert response.status_code == 202
        assert response.get_json()["count"] == 1