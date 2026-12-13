import json
from datetime import timedelta
from decimal import Decimal

from api import create_app
from api.clock import now_ist
from api.db_models import (GoldenProfileModel, IdentityLinkModel, MergeAuditModel,
                           SaleModel, SourceRecordModel)
from api.extensions import db

app = create_app()
client = app.test_client()


def post(source, payload):
    text = payload if isinstance(payload, str) else "\n".join(json.dumps(r) for r in payload)
    response = client.post(f"/api/v1/ingest/{source}", data=text,
                           content_type="application/x-ndjson")
    return response.status_code, response.get_json()


def summary(status, body):
    return f"{status} loaded={body['loaded']} rejected={body['rejected']}"


def show(label, value):
    print(f"{label:<42} {value}")


def golden_of(system, source_id):
    link = db.session.get(IdentityLinkModel, (system, source_id))
    return link.golden_id if link else None


def clean():
    links = IdentityLinkModel.query.filter(IdentityLinkModel.source_id.like("T4-%")).all()
    golden_ids = list({link.golden_id for link in links})
    SaleModel.query.filter(SaleModel.source_id.like("T4-%")).delete(synchronize_session=False)
    if golden_ids:
        MergeAuditModel.query.filter(
            MergeAuditModel.golden_id.in_(golden_ids)).delete(synchronize_session=False)
    IdentityLinkModel.query.filter(
        IdentityLinkModel.source_id.like("T4-%")).delete(synchronize_session=False)
    if golden_ids:
        GoldenProfileModel.query.filter(
            GoldenProfileModel.golden_id.in_(golden_ids)).delete(synchronize_session=False)
    SourceRecordModel.query.filter(
        SourceRecordModel.source_id.like("T4-%")).delete(synchronize_session=False)
    db.session.commit()


with app.app_context():
    clean()

    pos_asha = {"id": "T4-P1", "mobile": "098765 43210", "email": " Asha.Nair@Mail.com ",
                "name": "Asha  Nair", "store": "Kochi-01", "postcode": "682001",
                "address_line": "12 MG Road", "email_verified": True}
    ecom_asha = {"account_id": "T4-E1", "phone": "+91 98765 43210",
                 "email": "ASHA.NAIR@mail.com", "name": "Asha K Nair",
                 "postcode": "682001", "email_verified": True}
    loyalty_asha = {"member_id": "T4-L1", "mobile": "9876543210", "postcode": "682001"}

    show("1. pos: first record", summary(*post("pos", [pos_asha])))
    show("2. ecom: same verified email", summary(*post("ecom", [ecom_asha])))
    show("3. loyalty: same mobile", summary(*post("loyalty", [loyalty_asha])))

    asha = golden_of("pos", "T4-P1")
    same = {asha, golden_of("ecom", "T4-E1"), golden_of("loyalty", "T4-L1")}
    show("4. one golden profile for 3 records", len(same) == 1)
    show("5. link rules (ecom, loyalty)",
         db.session.get(IdentityLinkModel, ("ecom", "T4-E1")).match_rule + " "
         + db.session.get(IdentityLinkModel, ("loyalty", "T4-L1")).match_rule)
    show("6. T-01 stored mobile",
         db.session.get(SourceRecordModel, ("pos", "T4-P1")).mobile_norm)
    show("7. stored address_line",
         db.session.get(SourceRecordModel, ("pos", "T4-P1")).address_line)

    ravi = {"id": "T4-P2", "mobile": "9123456780", "email": None, "name": "Ravi Menon",
            "store": "Kochi-02", "postcode": "682016", "email_verified": False}
    show("8. pos: Ravi, no match", summary(*post("pos", [ravi])))
    show("9. Ravi has his own profile", golden_of("pos", "T4-P2") != asha)

    same_name = {"id": "T4-P3", "mobile": "9000000001", "email": "other@mail.com",
                 "name": "Asha Nair", "postcode": "682001", "email_verified": True}
    show("10. T-03: same name, other contacts", summary(*post("pos", [same_name])))
    show("11. T-03: separate profile", golden_of("pos", "T4-P3") != asha)

    unverified = {"id": "T4-P5", "mobile": "9000000002", "email": "asha.nair@mail.com",
                  "name": "Someone Else", "postcode": "682099", "email_verified": False}
    show("12. unverified email record", summary(*post("pos", [unverified])))
    show("13. unverified email: no match", golden_of("pos", "T4-P5") != asha)

    bad_mobile = {"id": "T4-P4", "mobile": "12345", "name": "Bad Mobile", "postcode": "1"}
    status, body = post("pos", [bad_mobile])
    show("14. invalid mobile", f"{summary(status, body)} {body['reasons'][0]['reason']}")
    status, body = post("pos", [pos_asha])
    show("15. same record again", f"{summary(status, body)} {body['reasons'][0]['reason']}")
    show("16. bad JSON line", summary(*post("pos", "this is not json")))
    show("17. unknown source", post("web", "")[0])

    audits = MergeAuditModel.query.filter_by(golden_id=asha).all()
    show("18. merge_audit rows for Asha",
         f"{len(audits)} {sorted(a.action for a in audits)} "
         f"{sorted(len(a.source_refs) for a in audits)}")

    now = now_ist()
    db.session.add_all([
        SaleModel(source_system="pos", source_id="T4-P1", category="Apparel",
                  amount=Decimal("4500.00"), sold_at=now - timedelta(days=60)),
        SaleModel(source_system="ecom", source_id="T4-E1", category="Apparel",
                  amount=Decimal("6200.00"), sold_at=now - timedelta(days=10)),
        SaleModel(source_system="pos", source_id="T4-P1", category="Grocery",
                  amount=Decimal("800.00"), sold_at=now - timedelta(days=5)),
    ])
    db.session.commit()
    loyalty_two = {"member_id": "T4-L2", "mobile": "+91 9876543210", "postcode": "682001"}
    show("19. sales added, loyalty L2 merges", summary(*post("loyalty", [loyalty_two])))
    profile = db.session.get(GoldenProfileModel, asha)
    show("20. recalculated profile",
         f"{profile.total_spend_12m} {profile.visits_12m} {profile.favourite_category}")

    clean()
    print("Cleaned up.")