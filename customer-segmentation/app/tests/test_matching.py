
from app.services.matching import (
    normalize_mobile,
    deterministic_match,
    probabilistic_match,
    match_records
)


def test_mobile_normalization():
    assert normalize_mobile("9876543210") == "9876543210"
    assert normalize_mobile("+91 98765 43210") == "9876543210"
    assert normalize_mobile("09876543210") == "9876543210"
    assert normalize_mobile("12345") is None


def test_deterministic_mobile_match():
    record1 = {
        "mobile": "9876543210",
        "email": "ashwin@example.com",
        "email_verified": False
    }

    record2 = {
        "mobile": "+91 98765 43210",
        "email": "different@example.com",
        "email_verified": False
    }

    assert deterministic_match(record1, record2) is True


def test_deterministic_verified_email_match():
    record1 = {
        "mobile": "9876543210",
        "email": "ashwin@example.com",
        "email_verified": True
    }

    record2 = {
        "mobile": "9123456780",
        "email": "ASHWIN@example.com",
        "email_verified": True
    }

    assert deterministic_match(record1, record2) is True


def test_name_alone_does_not_match():
    record1 = {
        "mobile": "9876543210",
        "email": "ashwin1@example.com",
        "email_verified": False,
        "name": "Ashwin Kumar",
        "postcode": "641001",
        "total_spend_12m": 10000
    }

    record2 = {
        "mobile": "9123456780",
        "email": "ashwin2@example.com",
        "email_verified": False,
        "name": "Ashwin Kumar",
        "postcode": "600001",
        "total_spend_12m": 10000
    }

    result = match_records(record1, record2)

    assert result["status"] == "no_match"


def test_probabilistic_auto_merge_threshold():
    record1 = {
        "name": "Ashwin Kumar",
        "postcode": "641001",
        "total_spend_12m": 10000
    }

    record2 = {
        "name": "Ashwin Kumar",
        "postcode": "641001",
        "total_spend_12m": 10000
    }

    result = probabilistic_match(record1, record2)

    assert result["score"] == 1.0
    assert result["status"] == "auto_merge"


def test_probabilistic_review_threshold():
    record1 = {
        "name": "Ashwin Kumar",
        "postcode": "641001",
        "total_spend_12m": 10000
    }

    record2 = {
        "name": "Ashwin Kumar",
        "postcode": "641001",
        "total_spend_12m": 0
    }

    result = probabilistic_match(record1, record2)

    assert result["score"] == 0.8
    assert result["status"] == "review"



def test_probabilistic_no_match_threshold():
    record1 = {
        "name": "Ashwin Kumar",
        "postcode": "641001",
        "total_spend_12m": 10000
    }

    record2 = {
        "name": "Rahul Sharma",
        "postcode": "641001",
        "total_spend_12m": 10000
    }

    result = probabilistic_match(record1, record2)

    assert result["score"] == 0.0
    assert result["status"] == "no_match"

def test_different_names_rejected():
    record1 = {
        "name": "Ashwin Kumar",
        "postcode": "641001",
        "total_spend_12m": 10000
    }

    record2 = {
        "name": "Rahul Sharma",
        "postcode": "641001",
        "total_spend_12m": 10000
    }

    result = probabilistic_match(record1, record2)

    assert result["score"] == 0.0
    assert result["status"] == "no_match"
