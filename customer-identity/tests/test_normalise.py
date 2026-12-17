import pytest
from app.services.normalise import (
    normalise_mobile, normalise_email, normalise_name, normalise_postcode,
)


def test_mobile_leading_zero_and_space():           # test case T-01
    assert normalise_mobile("098765 43210") == "+919876543210"


def test_mobile_ten_digits_gets_plus_91():
    assert normalise_mobile("9876543210") == "+919876543210"


def test_mobile_with_plus_and_dashes():
    assert normalise_mobile("+91 98765-43210") == "+919876543210"


def test_mobile_with_91_but_no_plus():
    assert normalise_mobile("919876543210") == "+919876543210"


def test_mobile_fewer_than_10_digits_rejected():    # rule R-01
    with pytest.raises(ValueError):
        normalise_mobile("12345")


def test_mobile_unknown_country_code_rejected():
    with pytest.raises(ValueError):
        normalise_mobile("123456789012")


def test_blank_mobile_is_none():
    assert normalise_mobile("") is None
    assert normalise_mobile("   ") is None
    assert normalise_mobile(None) is None


def test_email_trimmed_and_lowercase():
    assert normalise_email("  Ravi@Example.COM ") == "ravi@example.com"


def test_bad_email_rejected():
    with pytest.raises(ValueError):
        normalise_email("ravi.example.com")


def test_name_upper_case_without_punctuation():
    assert normalise_name("  o'brien,   ravi k. ") == "OBRIEN RAVI K"


def test_postcode_spaces_removed():
    assert normalise_postcode(" 628 001 ") == "628001"


# normalise functions are plain functions, so no app or database needed