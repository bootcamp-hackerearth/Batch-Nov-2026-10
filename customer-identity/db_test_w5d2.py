import csv
import json
import os
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

from api import create_app
from api.clock import now_ist
from api.db_models import (ConsentModel, GoldenProfileModel, IdentityLinkModel,
                           MergeAuditModel, SaleModel, SegmentMemberModel,
                           SegmentModel, SourceRecordModel)
from api.extensions import db

app = create_app()
client = app.test_client()
FIXED = "00000000-0000-0000-0000-0000000007f1"       # temporary profile for the cascade check
export_files = []


def post_ingest(rows):
    text = "\n".join(json.dumps(r) for r in rows)
    response = client.post("/api/v1/ingest/pos", data=text, content_type="application/x-ndjson")
    db.session.commit()          # end our own transaction so the next read sees fresh data
    body = response.get_json()
    summary = f"{response.status_code} loaded={body['loaded']} rejected={body['rejected']}"
    reason = body["reasons"][0]["reason"] if body["reasons"] else ""
    return f"{summary} {reason}".strip()


def call(method, url, body):
    response = client.open(url, method=method, json=body)
    db.session.commit()
    return response.status_code, response.get_json()


def golden_of(source_id):
    link = db.session.get(IdentityLinkModel, ("pos", source_id))
    return link.golden_id if link else None


def member_ids(segment_id):
    return {m.golden_id for m in SegmentMemberModel.query.filter_by(segment_id=segment_id).all()}


def show(label, value):
    print(f"{label:<46} {value}")


def clean():
    links = IdentityLinkModel.query.filter(IdentityLinkModel.source_id.like("T7-%")).all()
    golden_ids = list({link.golden_id for link in links}) + [FIXED]
    SegmentModel.query.filter(SegmentModel.name.like("T7-%")).delete(synchronize_session=False)
    ConsentModel.query.filter(ConsentModel.golden_id.in_(golden_ids)).delete(synchronize_session=False)
    MergeAuditModel.query.filter(MergeAuditModel.golden_id.in_(golden_ids)).delete(synchronize_session=False)
    IdentityLinkModel.query.filter(IdentityLinkModel.source_id.like("T7-%")).delete(synchronize_session=False)
    GoldenProfileModel.query.filter(GoldenProfileModel.golden_id.in_(golden_ids)).delete(synchronize_session=False)
    SaleModel.query.filter(SaleModel.source_id.like("T7-%")).delete(synchronize_session=False)
    SourceRecordModel.query.filter(SourceRecordModel.source_id.like("T7-%")).delete(synchronize_session=False)
    db.session.commit()


with app.app_context():
    clean()
    now = now_ist()

    # sales go in first (there is no foreign key), so each profile is calculated with them
    sales = [("T7-A", "Apparel", "12000.00"), ("T7-B", "Apparel", "15000.00"),
             ("T7-C", "Apparel", "20000.00"), ("T7-D", "Apparel", "500.00"),
             ("T7-E", "Grocery", "11000.00")]
    db.session.add_all([SaleModel(source_system="pos", source_id=sid, category=cat,
                                  amount=Decimal(amount), sold_at=now - timedelta(days=5))
                        for sid, cat, amount in sales])
    db.session.commit()

    under_18 = (now.date() - timedelta(days=15 * 365)).isoformat()
    people = [
        {"id": "T7-A", "mobile": "9700000001", "name": "Anita Rao", "postcode": "777001",
         "date_of_birth": "1990-05-01"},
        {"id": "T7-B", "mobile": "9700000002", "name": "Bala Iyer", "postcode": "777002"},
        {"id": "T7-C", "mobile": "9700000003", "name": "Chitra Nair", "postcode": "777003",
         "date_of_birth": under_18},
        {"id": "T7-D", "mobile": "9700000004", "name": "Deepak Rao", "postcode": "777004"},
        {"id": "T7-E", "mobile": "9700000005", "name": "Esha Menon", "postcode": "777005"},
    ]
    show("1. pos batch: 5 customers", post_ingest(people))
    show("2. invalid date_of_birth", post_ingest(
        [{"id": "T7-X", "mobile": "9700000006", "name": "Bad Dob", "postcode": "777006",
          "date_of_birth": "not-a-date"}]))

    granted = []
    for sid in ("T7-A", "T7-C", "T7-D", "T7-E"):          # Bala has no consent record
        status, _ = call("PUT", f"/api/v1/consent/{golden_of(sid)}",
                         {"purpose": "marketing_email", "granted": True, "source": "web"})
        granted.append(status == 200)
    show("3. consent granted (4 profiles)", all(granted))

    rule = {"all": [{"field": "total_spend_12m", "op": ">=", "value": 10000},
                    {"field": "favourite_category", "op": "=", "value": "Apparel"}]}
    status, body = call("POST", "/api/v1/segments", {"name": "T7-big apparel spenders",
                                                     "rule_json": rule})
    seg = body["segment_id"]
    show("4. create segment", f"{status} {body['member_count']}")
    show("5. sample names (masked)", sorted(body["samples"]))
    show("6. member rows saved, member_count",
         f"{len(member_ids(seg))} {db.session.get(SegmentModel, seg).member_count}")
    show("7. under-18 customer not a member", golden_of("T7-C") not in member_ids(seg))

    bad = lambda r: call("POST", "/api/v1/segments", {"name": "T7-bad", "rule_json": r})[0]
    show("8. rule with 'religion'",
         bad({"all": [{"field": "religion", "op": "=", "value": "x"}]}))
    show("9. rule with 'date_of_birth'",
         bad({"all": [{"field": "date_of_birth", "op": ">", "value": "2000-01-01"}]}))
    show("10. rule with bad operator",
         bad({"all": [{"field": "total_spend_12m", "op": "~", "value": 5}]}))
    show("11. missing name", call("POST", "/api/v1/segments", {"rule_json": rule})[0])

    status, body = call("POST", f"/api/v1/segments/{seg}/export", {"channel": "email"})
    show("12. export email", f"{status} {body['count']}")
    path = os.path.join(app.config["EXPORT_DIR"], body["export_id"] + ".csv")
    export_files.append(path)
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    show("13. export file header, data rows", f"{rows[0]} {len(rows) - 1}")
    show("14. export sms (nobody consented)",
         call("POST", f"/api/v1/segments/{seg}/export", {"channel": "sms"})[0])
    show("15. unknown channel",
         call("POST", f"/api/v1/segments/{seg}/export", {"channel": "fax"})[0])
    show("16. unknown segment",
         call("POST", f"/api/v1/segments/{uuid4()}/export", {"channel": "email"})[0])
    show("17. segment id that is not a UUID",
         call("POST", "/api/v1/segments/abc/export", {"channel": "email"})[0])

    status, _ = call("PUT", f"/api/v1/consent/{golden_of('T7-A')}",
                     {"purpose": "marketing_email", "granted": False, "source": "app"})
    show("18. withdraw marketing_email (Anita)", status)
    show("19. removed from segment, member_count",
         f"{len(member_ids(seg))} {db.session.get(SegmentModel, seg).member_count}")
    status, _ = call("PUT", f"/api/v1/consent/{golden_of('T7-B')}",
                     {"purpose": "analytics", "granted": False, "source": "web"})
    show("20. analytics withdrawal keeps Bala", f"{status} {len(member_ids(seg))}")
    show("21. export email after withdrawal",
         call("POST", f"/api/v1/segments/{seg}/export", {"channel": "email"})[0])

    db.session.add(GoldenProfileModel(
        golden_id=FIXED, mobile=None, email=None, name="T7 TEMP", first_seen=date(2026, 1, 1),
        last_seen=date(2026, 1, 1), total_spend_12m=0, visits_12m=0,
        favourite_category="Unknown"))
    db.session.flush()
    db.session.add(SegmentMemberModel(segment_id=seg, golden_id=FIXED))
    db.session.commit()
    GoldenProfileModel.query.filter_by(golden_id=FIXED).delete(synchronize_session=False)
    db.session.commit()
    show("22. member row disappears with its profile",
         SegmentMemberModel.query.filter_by(golden_id=FIXED).count() == 0)

    clean()
    for file_path in export_files:
        if os.path.exists(file_path):
            os.remove(file_path)
    print("Cleaned up.")