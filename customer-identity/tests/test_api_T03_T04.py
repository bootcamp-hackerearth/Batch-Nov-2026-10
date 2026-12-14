from decimal import Decimal

from api.db_models import GoldenProfileModel, ReviewQueueModel
from tests.api_helpers import add_sales, ingest, link_of

# spend vectors {Apparel: 3000} and {Apparel: 3000, Grocery: 4000} have cosine similarity 0.6
POS_SALES = [("Apparel", 3000)]
ECOM_SALES = [("Apparel", 3000), ("Grocery", 4000)]


# ---------- T-03: name alone does not match ----------

def test_t03_same_name_different_contacts_stay_separate(api_client):
    ingest(api_client, "pos", [{"id": "P1", "mobile": "9810000001", "email": "a@mail.com",
                                "name": "Asha Nair", "postcode": "682001",
                                "email_verified": True}])
    ingest(api_client, "ecom", [{"account_id": "E1", "phone": "9820000002",
                                 "email": "b@mail.com", "name": "Asha Nair",
                                 "postcode": "695001", "email_verified": True}])
    assert GoldenProfileModel.query.count() == 2
    assert api_client.get("/api/v1/review-queue").get_json() == []


def test_t03_same_name_and_postcode_without_address_is_not_enough(api_client):
    ingest(api_client, "pos", [{"id": "P1", "mobile": "9810000001",
                                "name": "Asha Nair", "postcode": "682001"}])
    ingest(api_client, "ecom", [{"account_id": "E1", "phone": "9820000002",
                                 "email": "b@mail.com", "name": "Asha Nair",
                                 "postcode": "682001", "email_verified": True}])
    assert GoldenProfileModel.query.count() == 2                # score is only 0.5
    assert api_client.get("/api/v1/review-queue").get_json() == []


# ---------- T-04: probabilistic thresholds ----------

def _pair(client, ecom_address, pos_sales=(), ecom_sales=()):
    """Same name and postcode, different mobile and email, so only F-03 can link them."""
    add_sales("pos", "P1", pos_sales)
    add_sales("ecom", "E1", ecom_sales)
    ingest(client, "pos", [{"id": "P1", "mobile": "9810000001", "name": "Priya Menon",
                            "postcode": "682020", "address_line": "5 Park Lane"}])
    ingest(client, "ecom", [{"account_id": "E1", "phone": "9820000002",
                             "email": "priya@mail.com", "name": "Priya Menon",
                             "postcode": "682020", "address_line": ecom_address,
                             "email_verified": True}])


def test_t04_score_092_is_merged_automatically(api_client):
    _pair(api_client, "5 Park Lane", POS_SALES, ECOM_SALES)       # 0.5 + 0.3 + 0.2 * 0.6
    assert GoldenProfileModel.query.count() == 1
    link = link_of("ecom", "E1")
    assert link.match_rule == "probabilistic"
    assert link.score == Decimal("0.920")
    assert ReviewQueueModel.query.count() == 0


def test_t04_score_080_goes_to_the_review_queue(api_client):
    _pair(api_client, "5 Park Lane")                              # 0.5 + 0.3 + 0
    assert GoldenProfileModel.query.count() == 2
    items = api_client.get("/api/v1/review-queue").get_json()
    assert len(items) == 1
    assert items[0]["score"] == 0.8


def test_t04_score_below_070_takes_no_action(api_client):
    _pair(api_client, "99 Other Street", POS_SALES, ECOM_SALES)   # 0.5 + 0 + 0.2 * 0.6 = 0.62
    assert GoldenProfileModel.query.count() == 2
    assert ReviewQueueModel.query.count() == 0