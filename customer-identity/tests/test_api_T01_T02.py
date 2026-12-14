import pytest

from api.db_models import GoldenProfileModel, MergeAuditModel, SourceRecordModel
from api.extensions import db
from tests.api_helpers import ingest, link_of

POS_ASHA = {"id": "P1", "mobile": "9810000001", "email": "asha@mail.com",
            "name": "Asha Nair", "postcode": "682001", "email_verified": True}
ECOM_OTHER_NAME = {"account_id": "E1", "phone": "9820000002", "email": "ASHA@mail.com",
                   "name": "Ravi Menon", "postcode": "695001", "email_verified": True}


# ---------- T-01: mobile normalisation ----------

@pytest.mark.parametrize("raw_mobile", ["098765 43210", "9876543210", "+91 98765 43210"])
def test_t01_mobile_is_stored_in_e164(api_client, raw_mobile):
    response = ingest(api_client, "pos", [{"id": "P1", "mobile": raw_mobile,
                                           "name": "Asha Nair", "postcode": "682001"}])
    assert response.status_code == 200
    assert response.get_json()["loaded"] == 1
    assert db.session.get(SourceRecordModel, ("pos", "P1")).mobile_norm == "+919876543210"


def test_t01_number_with_fewer_than_10_digits_is_rejected(api_client):
    response = ingest(api_client, "pos", [{"id": "P1", "mobile": "12345",
                                           "name": "Asha Nair", "postcode": "682001"}])
    body = response.get_json()
    assert body["loaded"] == 0 and body["rejected"] == 1
    assert body["reasons"][0]["reason"] == "invalid mobile"
    assert db.session.get(SourceRecordModel, ("pos", "P1")) is None


# ---------- T-02: deterministic link ----------

def test_t02_same_verified_email_gives_one_golden_profile(api_client):
    ingest(api_client, "pos", [POS_ASHA])
    response = ingest(api_client, "ecom", [ECOM_OTHER_NAME])    # different name, same email
    assert response.get_json()["loaded"] == 1
    assert GoldenProfileModel.query.count() == 1
    assert link_of("ecom", "E1").match_rule == "email"
    assert link_of("ecom", "E1").golden_id == link_of("pos", "P1").golden_id
    audits = MergeAuditModel.query.all()
    assert len(audits) == 1 and audits[0].action == "merge"


def test_t02_unverified_email_does_not_merge(api_client):
    ingest(api_client, "pos", [POS_ASHA])
    ingest(api_client, "ecom", [{**ECOM_OTHER_NAME, "email_verified": False}])
    assert GoldenProfileModel.query.count() == 2
    assert link_of("ecom", "E1").golden_id != link_of("pos", "P1").golden_id


def test_t02_same_mobile_gives_one_golden_profile(api_client):
    ingest(api_client, "pos", [POS_ASHA])
    ingest(api_client, "loyalty", [{"member_id": "L1", "mobile": "9810000001",
                                    "postcode": "695001"}])
    assert GoldenProfileModel.query.count() == 1
    assert link_of("loyalty", "L1").match_rule == "mobile"