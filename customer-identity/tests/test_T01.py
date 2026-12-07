from datetime import datetime

import pytest

from ingest.normalise import (InvalidMobileError, load_records, normalise_email,
                              normalise_mobile, normalise_name, read_ndjson)

LOADED = datetime(2026, 12, 2)


def test_t01_mobile_normalisation():
    assert normalise_mobile("098765 43210") == "+919876543210"


@pytest.mark.parametrize("raw, expected", [
    ("098765 43210", "+919876543210"),
    ("9876543210", "+919876543210"),
    ("+919876543210", "+919876543210"),
    ("919876543210", "+919876543210"),
    ("", None),
    ("   ", None),
    (None, None),
])
def test_normalise_mobile(raw, expected):
    assert normalise_mobile(raw) == expected


@pytest.mark.parametrize("raw", ["12345", "98765432", "+12345", "+1234567890123456", "abc"])
def test_normalise_mobile_invalid_raises(raw):
    with pytest.raises(InvalidMobileError, match="R-01"):
        normalise_mobile(raw)


def test_invalid_mobile_error_is_a_value_error():
    assert issubclass(InvalidMobileError, ValueError)


def test_normalise_mobile_50_sample_inputs():
    for i in range(50):
        digits = f"98765{i:05d}"
        assert normalise_mobile(digits) == "+91" + digits
        assert normalise_mobile("0" + digits) == "+91" + digits


@pytest.mark.parametrize("raw, expected", [
    ("  Asha@B.com ", "asha@b.com"),
    ("no-at-sign", None),
    (None, None),
])
def test_normalise_email(raw, expected):
    assert normalise_email(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("Asha  Nair.", "ASHA NAIR"),
    ("  o'neil,  jo ", "ONEIL JO"),
    ("...", None),
    (None, None),
])
def test_normalise_name(raw, expected):
    assert normalise_name(raw) == expected


def test_load_records_pos_and_rejections():
    rows = [
        {"id": "P1", "mobile": "098765 43210", "email": " Asha@B.com ",
         "name": "Asha  Nair.", "postcode": "670101", "email_verified": True},
        {"id": "P2", "mobile": "12345"},
        {"mobile": "9876543210"},
    ]
    records, rejected = load_records("pos", rows, LOADED)
    assert len(records) == 1
    r = records[0]
    assert (r.mobile_norm, r.email_norm, r.name_norm) == ("+919876543210", "asha@b.com", "ASHA NAIR")
    assert r.email_verified is True
    assert r.postcode == "670101"
    assert r.loaded_at == LOADED
    assert {"source_id": "P2", "reason": "invalid mobile"} in rejected
    assert {"source_id": None, "reason": "missing id"} in rejected


def test_load_records_email_not_verified_by_default():
    records, _ = load_records("pos", [{"id": "P1", "email": "a@b.com"}], LOADED)
    assert records[0].email_verified is False


def test_load_records_ecom_uses_account_id_and_phone():
    rows = [{"account_id": "E1", "phone": "9876543210", "email": "x@y.com"}]
    records, rejected = load_records("ecom", rows, LOADED)
    assert records[0].source_id == "E1"
    assert records[0].mobile_norm == "+919876543210"
    assert rejected == []


def test_load_records_loyalty_mobile_as_plain_number():
    records, rejected = load_records("loyalty", [{"member_id": "L1", "mobile": "098765 43210"}], LOADED)
    assert records[0].mobile_norm == "+919876543210"
    assert rejected == []


def test_load_records_unknown_source():
    with pytest.raises(ValueError):
        load_records("fax", [], LOADED)


def test_read_ndjson(tmp_path):
    path = tmp_path / "rows.ndjson"
    path.write_text('{"id": "P1"}\n\n{"id": "P2"}\n', encoding="utf-8")
    assert read_ndjson(str(path)) == [{"id": "P1"}, {"id": "P2"}]