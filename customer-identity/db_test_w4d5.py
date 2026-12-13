import json
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import or_

from api import create_app
from api.clock import now_ist
from api.db_models import (GoldenProfileModel, IdentityLinkModel, MergeAuditModel,
                           ReviewQueueModel, SaleModel, SourceRecordModel)
from api.extensions import db

app = create_app()
client = app.test_client()


def post(source, rows):
    text = "\n".join(json.dumps(r) for r in rows)
    response = client.post(f"/api/v1/ingest/{source}", data=text,
                           content_type="application/x-ndjson")
    db.session.commit()          # end our own transaction so the next read sees fresh data
    body = response.get_json()
    return f"{response.status_code} loaded={body['loaded']} rejected={body['rejected']}"


def decide(item_id, decision="merge", reviewer="analyst1"):
    body = {}
    if decision is not None:
        body["decision"] = decision
    if reviewer is not None:
        body["reviewer"] = reviewer
    response = client.post(f"/api/v1/review-queue/{item_id}/decision", json=body)
    db.session.commit()
    return response.status_code, response.get_json()


def open_items():
    items = client.get("/api/v1/review-queue").get_json()
    db.session.commit()
    return [i for i in items if i["pair"][0]["source_id"].startswith("T5-")]


def golden_of(system, source_id):
    link = db.session.get(IdentityLinkModel, (system, source_id))
    return link.golden_id if link else None


def show(label, value):
    print(f"{label:<44} {value}")


def clean():
    links = IdentityLinkModel.query.filter(IdentityLinkModel.source_id.like("T5-%")).all()
    golden_ids = list({link.golden_id for link in links})
    ReviewQueueModel.query.filter(or_(
        ReviewQueueModel.record_a_id.like("T5-%"),
        ReviewQueueModel.record_b_id.like("T5-%"))).delete(synchronize_session=False)
    SaleModel.query.filter(SaleModel.source_id.like("T5-%")).delete(synchronize_session=False)
    if golden_ids:
        MergeAuditModel.query.filter(
            MergeAuditModel.golden_id.in_(golden_ids)).delete(synchronize_session=False)
    IdentityLinkModel.query.filter(
        IdentityLinkModel.source_id.like("T5-%")).delete(synchronize_session=False)
    if golden_ids:
        GoldenProfileModel.query.filter(
            GoldenProfileModel.golden_id.in_(golden_ids)).delete(synchronize_session=False)
    SourceRecordModel.query.filter(
        SourceRecordModel.source_id.like("T5-%")).delete(synchronize_session=False)
    db.session.commit()


with app.app_context():
    clean()

    # --- a probable match goes to the review queue, then the reviewer merges it
    priya_pos = {"id": "T5-P1", "mobile": "9111111111", "name": "Priya Menon",
                 "postcode": "682020", "address_line": "5 Park Lane"}
    priya_ecom = {"account_id": "T5-E1", "phone": "9222222222", "email": "priya@mail.com",
                  "name": "Priya Menon", "postcode": "682020", "address_line": "5 Park Lane",
                  "email_verified": True}
    show("1. pos: Priya", post("pos", [priya_pos]))
    show("2. ecom: Priya, same address, no spend", post("ecom", [priya_ecom]))
    show("3. two separate golden profiles",
         golden_of("pos", "T5-P1") != golden_of("ecom", "T5-E1"))

    items = open_items()
    show("4. open review items", len(items))
    item = items[0]
    show("5. score, address fields", f"{item['score']} {item['fields']['address_line']}")

    status, body = decide(item["item_id"], "merge")
    show("6. decision: merge", f"{status} {body['status']}")
    show("7. Priya is now one golden profile",
         golden_of("pos", "T5-P1") == golden_of("ecom", "T5-E1"))
    audits = MergeAuditModel.query.filter_by(golden_id=golden_of("pos", "T5-P1")).all()
    show("8. merge_audit rows for Priya",
         f"{len(audits)} {[a.action for a in audits]} {[len(a.source_refs) for a in audits]}")

    show("9. same decision again", decide(item["item_id"])[0])
    show("10. unknown item id", decide(str(uuid4()))[0])
    show("11. id that is not a UUID", decide("abc")[0])
    show("12. bad decision value", decide(item["item_id"], "maybe")[0])
    show("13. missing reviewer", decide(item["item_id"], "merge", None)[0])

    # --- keep_separate
    karan_pos = {"id": "T5-P2", "mobile": "9333333333", "name": "Karan Nair",
                 "postcode": "682030", "address_line": "7 Lake Road"}
    karan_ecom = {"account_id": "T5-E2", "phone": "9444444444", "name": "Karan Nair",
                  "postcode": "682030", "address_line": "7 Lake Road"}
    show("14. pos: Karan", post("pos", [karan_pos]))
    show("15. ecom: Karan", post("ecom", [karan_ecom]))
    items = open_items()
    show("16. open review items", len(items))
    status, body = decide(items[0]["item_id"], "keep_separate")
    show("17. decision: keep_separate", f"{status} {body['status']}")
    show("18. Karan still two golden profiles",
         golden_of("pos", "T5-P2") != golden_of("ecom", "T5-E2"))

    # --- score below 0.70: nothing happens
    priya_far = {"id": "T5-P4", "mobile": "9777777777", "name": "Priya Menon",
                 "postcode": "682020", "address_line": "99 Other Street"}
    show("19. low score: Priya, other address", post("pos", [priya_far]))
    show("20. open review items (none expected)", len(open_items()))

    # --- score 0.90 or more: merged automatically (sales loaded first)
    meera_pos = {"id": "T5-P3", "mobile": "9555555555", "name": "Meera Das",
                 "postcode": "682040", "address_line": "9 Hill Rd"}
    meera_ecom = {"account_id": "T5-E3", "phone": "9666666666", "name": "Meera Das",
                  "postcode": "682040", "address_line": "9 Hill Rd"}
    show("21. pos: Meera", post("pos", [meera_pos]))
    now = now_ist()
    db.session.add_all([
        SaleModel(source_system="pos", source_id="T5-P3", category="Apparel",
                  amount=Decimal("5000.00"), sold_at=now - timedelta(days=20)),
        SaleModel(source_system="ecom", source_id="T5-E3", category="Apparel",
                  amount=Decimal("3000.00"), sold_at=now - timedelta(days=10)),
    ])
    db.session.commit()
    show("22. ecom: Meera, similar spend", post("ecom", [meera_ecom]))
    show("23. Meera auto-merged into one profile",
         golden_of("pos", "T5-P3") == golden_of("ecom", "T5-E3"))
    link = db.session.get(IdentityLinkModel, ("ecom", "T5-E3"))
    show("24. link rule and score of E3", f"{link.match_rule} {link.score}")
    show("25. open review items (none expected)", len(open_items()))
    profile = db.session.get(GoldenProfileModel, golden_of("pos", "T5-P3"))
    show("26. recalculated Meera profile",
         f"{profile.total_spend_12m} {profile.visits_12m} {profile.favourite_category}")

    clean()
    print("Cleaned up.")