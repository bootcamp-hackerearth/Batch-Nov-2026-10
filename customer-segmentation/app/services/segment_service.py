from app.models import GoldenProfile


ALLOWED_FIELDS = {
    "total_spend_12m",
    "visits_12m",
    "favourite_category",
    "name"
}

ALLOWED_OPERATORS = {
    "equals",
    "greater_than",
    "less_than",
    "contains"
}


def validate_rule(rule):
    if not isinstance(rule, dict):
        return False

    if "conditions" in rule:
        conditions = rule["conditions"]

        if not isinstance(conditions, list) or not conditions:
            return False

        if rule.get("logic") not in {"AND", "OR"}:
            return False

        return all(validate_rule(condition) for condition in conditions)

    field = rule.get("field")
    operator = rule.get("operator")

    if field not in ALLOWED_FIELDS:
        return False

    if operator not in ALLOWED_OPERATORS:
        return False

    if "value" not in rule:
        return False

    if operator in {"greater_than", "less_than"}:
        return isinstance(rule["value"], (int, float))

    return isinstance(rule["value"], str)


def evaluate_condition(profile, rule):
    field_value = getattr(profile, rule["field"])
    expected_value = rule["value"]
    operator = rule["operator"]

    if field_value is None:
        return False

    if operator == "equals":
        return str(field_value).lower() == str(expected_value).lower()

    if operator == "greater_than":
        return field_value > expected_value

    if operator == "less_than":
        return field_value < expected_value

    if operator == "contains":
        return expected_value.lower() in str(field_value).lower()

    return False


def evaluate_rule(profile, rule):
    if "conditions" not in rule:
        return evaluate_condition(profile, rule)

    results = [
        evaluate_rule(profile, condition)
        for condition in rule["conditions"]
    ]

    if rule["logic"] == "AND":
        return all(results)

    return any(results)


def get_matching_profiles(rule):
    profiles = GoldenProfile.query.all()

    return [
        profile
        for profile in profiles
        if evaluate_rule(profile, rule)
    ]