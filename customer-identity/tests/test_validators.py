from app.utils.validators import validate_consent_data, validate_segment_data


def test_valid_consent_has_no_errors():
    data = {"purpose": "marketing_sms", "granted": False, "source": "store"}
    assert validate_consent_data(data) == {}


def test_missing_consent_fields_reported_one_by_one():
    errors = validate_consent_data({})
    assert set(errors) == {"purpose", "granted", "source"}


def test_unknown_purpose_message():
    data = {"purpose": "telepathy", "granted": True, "source": "web"}
    errors = validate_consent_data(data)
    assert "purpose" in errors
    assert "marketing_email" in errors["purpose"]   # message lists the allowed values


def test_granted_must_be_true_or_false():
    data = {"purpose": "analytics", "granted": "yes", "source": "web"}
    assert "granted" in validate_consent_data(data)


def test_consent_body_must_be_object():
    assert "body" in validate_consent_data(["not", "an", "object"])


def test_valid_segment_has_no_errors():
    data = {"name": "Big spenders", "rule_json": {"all": []} or {"x": 1}}
    assert validate_segment_data(data) == {}


def test_segment_empty_name_rejected():
    errors = validate_segment_data({"name": "   ", "rule_json": {"x": 1}})
    assert "name" in errors


def test_segment_rule_must_be_object():
    errors = validate_segment_data({"name": "A", "rule_json": "total_spend > 10"})
    assert "rule_json" in errors


# notes: validators are plain functions, so these tests need no database or app