import json
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from api import create_app
from api.clock import now_ist
from api.db_models import (ConsentModel, GoldenProfileModel, IdentityLinkModel,
                           MergeAuditModel, SaleModel, SourceRecordModel)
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


def unmerge(golden_id, body):
    response = client.post(f"/api/v1/golden/{golden_id}/unmerge", json=body)
    db.session.commit()
    return response.status_code, response.get_json()


def consent_put(golden_id, body):
    response = client.put(f"/api/v1/consent/{golden_id}", json=body)
    db.session.commit()
    return response.status_code, response.get_json()


def golden_of(system, source_id):
    link = db.session.get(IdentityLinkModel, (system, source_id))
    return link.golden_id if link else None


def profile_text(golden_id):
    p = db.session.get(GoldenProfileModel, golden_id)
    return f"{p.total_spend_12m} {p.visits_12m} {p.favourite_category}"


def show(label, value):
    print(f"{label:<44} {value}")


def clean():
    links = IdentityLinkModel.query.filter(IdentityLinkModel.source_id.like("T6-%")).all()
    golden_ids = list({link.golden_id for link in links})
    SaleModel.query.filter(SaleModel.source_id.like("T6-%")).delete(synchronize_session=False)
    if golden_ids:
        ConsentModel.query.filter(
            ConsentModel.golden_id.in_(golden_ids)).delete(synchronize_session=False)
        MergeAuditModel.query.filter(
            MergeAuditModel.golden_id.in_(golden_ids)).delete(synchronize_session=False)
    IdentityLinkModel.query.filter(
        IdentityLinkModel.source_id.like("T6-%")).delete(synchronize_session=False)
    if golden_ids:
        GoldenProfileModel.query.filter(
            GoldenProfileModel.golden_id.in_(golden_ids)).delete(synchronize_session=False)
    SourceRecordModel.query.filter(
        SourceRecordModel.source_id.like("T6-%")).delete(synchronize_session=False)
    db.session.commit()


with app.app_context():
    clean()

    # --- build one golden profile with 3 links
    pos = {"id": "T6-P1", "mobile": "9810000001", "email": "uma@mail.com",
           "name": "Uma Pillai", "postcode": "695001", "email_verified": True}
    ecom = {"account_id": "T6-E1", "phone": "9820000002", "email": "uma@mail.com",
            "name": "Uma P", "postcode": "695099", "email_verified": True}
    loyalty = {"member_id": "T6-L1", "mobile": "9810000001", "postcode": "695001"}
    show("1. pos: Uma", post("pos", [pos]))
    show("2. ecom: Uma, same verified email", post("ecom", [ecom]))
    show("3. loyalty: Uma, same mobile", post("loyalty", [loyalty]))
    g = golden_of("pos", "T6-P1")
    same = g == golden_of("ecom", "T6-E1") == golden_of("loyalty", "T6-L1")
    show("4. one golden profile, number of links",
         f"{same} {IdentityLinkModel.query.filter_by(golden_id=g).count()}")

    now = now_ist()
    db.session.add_all([
        SaleModel(source_system="pos", source_id="T6-P1", category="Apparel",
                  amount=Decimal("4500.00"), sold_at=now - timedelta(days=30)),
        SaleModel(source_system="ecom", source_id="T6-E1", category="Apparel",
                  amount=Decimal("6200.00"), sold_at=now - timedelta(days=10)),
    ])
    db.session.commit()

    # --- T-05: unmerge one record
    status, body = unmerge(g, {"source_system": "ecom", "source_id": "T6-E1",
                               "reason": "different person"})
    new_g = golden_of("ecom", "T6-E1")
    show("5. unmerge ecom record", f"{status} {body['new_golden_id'] == new_g}")
    show("6. two golden profiles, links each",
         f"{g != new_g} {IdentityLinkModel.query.filter_by(golden_id=g).count()} "
         f"{IdentityLinkModel.query.filter_by(golden_id=new_g).count()}")
    show("7. original profile recalculated", profile_text(g))
    show("8. new profile recalculated", profile_text(new_g))
    audits = MergeAuditModel.query.filter_by(golden_id=g, action="unmerge").all()
    show("9. merge_audit unmerge rows",
         f"{len(audits)} {[(r['source_system'], r['source_id']) for r in audits[0].source_refs]}")
    link = db.session.get(IdentityLinkModel, ("ecom", "T6-E1"))
    show("10. new link rule and score", f"{link.match_rule} {link.score}")

    show("11. unmerge the only link",
         unmerge(new_g, {"source_system": "ecom", "source_id": "T6-E1"})[0])
    show("12. unknown golden id",
         unmerge(str(uuid4()), {"source_system": "ecom", "source_id": "T6-E1"})[0])
    show("13. golden id that is not a UUID",
         unmerge("abc", {"source_system": "ecom", "source_id": "T6-E1"})[0])
    show("14. record not linked to this profile",
         unmerge(g, {"source_system": "ecom", "source_id": "T6-E1"})[0])
    show("15. missing source_id", unmerge(g, {"source_system": "ecom"})[0])

    # --- consent
    status, body = consent_put(g, {"purpose": "marketing_email", "granted": True,
                                   "source": "web"})
    show("16. consent: grant marketing_email",
         f"{status} {body['consent']['marketing_email']}")
    status, body = consent_put(g, {"purpose": "marketing_sms", "granted": True,
                                   "source": "store"})
    show("17. consent: grant marketing_sms", f"{status} {body['consent']['marketing_sms']}")
    status, body = consent_put(g, {"purpose": "marketing_email", "granted": False,
                                   "source": "app"})
    show("18. consent: withdraw marketing_email",
         f"{status} {body['consent']['marketing_email']}")
    show("19. flags now", {k: body["consent"][k] for k in sorted(body["consent"])})
    show("20. consent history rows kept", ConsentModel.query.filter_by(golden_id=g).count())

    good = {"purpose": "analytics", "granted": True, "source": "web"}
    show("21. unknown purpose",
         consent_put(g, {**good, "purpose": "marketing_fax"})[0])
    show("22. unknown source", consent_put(g, {**good, "source": "sms"})[0])
    show("23. granted is not true/false", consent_put(g, {**good, "granted": "yes"})[0])
    show("24. unknown golden id", consent_put(str(uuid4()), good)[0])
    show("25. id that is not a UUID", consent_put("abc", good)[0])
    show("26. new (unmerged) profile consent rows",
         ConsentModel.query.filter_by(golden_id=new_g).count())

    clean()
    print("Cleaned up.")