import operator
from datetime import date

from sqlalchemy import func, select, or_
from sqlalchemy.orm import aliased

from app.extensions import db
from app.models import GoldenProfile, Consent
from app.utils.validators import ALLOWED_PURPOSES


OPERATORS = {
    "=": operator.eq,
    "!=": operator.ne,
    ">": operator.gt,
    ">=": operator.ge,
    "<": operator.lt,
    "<=": operator.le,
}


FIELD_TYPES = {
    "total_spend_12m": "number",
    "visits_12m": "number",
    "favourite_category": "text",
    "first_seen": "date",
    "last_seen": "date",
}


SENSITIVE_FIELDS = (
    "health", "health_condition", "religion",
    "precise_location", "location", "latitude", "longitude", "gps",
    "date_of_birth", "dob", "birth_date",
)

# rule R-07: customers in this age band are in NO marketing segment
UNDER_18 = "under_18"

# ---------------------
# 1) checking a recipe
# ---------------------

def check_value(kind, value):
    # returns a message if the value is wrong for this kind of field, else None
    if kind == "consent":
        return None if isinstance(value, bool) else "value must be true or false"

    if kind == "number":
        # bool is a kind of int in Python, so True must be refused on purpose
        is_number = isinstance(value, (int, float)) and not isinstance(value, bool)
        return None if is_number else "value must be a number"

    if kind == "text":
        ok = isinstance(value, str) and value.strip() != "" and len(value) <= 100
        return None if ok else "value must be a non-empty text of at most 100 characters"

    if kind == "date":
        try:
            date.fromisoformat(value)
        except (TypeError, ValueError):
            return "value must be a date like 2026-06-01"
        return None


def check_condition(prefix, condition):
    # checks ONE condition like {"field": "visits_12m", "op": ">=", "value": 3}
    if not isinstance(condition, dict):
        return {prefix: "each condition must be an object with field, op and value"}

    field = condition.get("field")
    if not isinstance(field, str) or not field.strip():
        return {f"{prefix}.field": "field is required"}

    if field.lower() in SENSITIVE_FIELDS:
        return {f"{prefix}.field": f"'{field}' is a sensitive attribute and cannot be used for targeting"}

    if field.startswith("consent."):
        purpose = field[len("consent."):]
        if purpose not in ALLOWED_PURPOSES:
            return {f"{prefix}.field": f"unknown consent purpose '{purpose}'. Allowed: " + ", ".join(ALLOWED_PURPOSES)}
        kind = "consent"
    elif field in FIELD_TYPES:
        kind = FIELD_TYPES[field]
    else:
        allowed = ", ".join(list(FIELD_TYPES) + ["consent.<purpose>"])
        return {f"{prefix}.field": f"unknown field '{field}'. Allowed: {allowed}"}

    errors = {}

    
    if kind == "consent":
        allowed_ops = ("=",)
    elif kind == "text":
        allowed_ops = ("=", "!=")
    else:
        allowed_ops = tuple(OPERATORS)
    if condition.get("op") not in allowed_ops:
        errors[f"{prefix}.op"] = f"op for '{field}' must be one of: " + ", ".join(allowed_ops)

    if "value" not in condition:
        errors[f"{prefix}.value"] = "value is required"
    else:
        problem = check_value(kind, condition["value"])
        if problem:
            errors[f"{prefix}.value"] = problem

    return errors


def validate_rule(rule_json):
    # returns a dict of problems. An empty dict {} means the recipe is fine.
    if not isinstance(rule_json, dict) or set(rule_json) != {"all"}:
        return {"rule_json": 'rule_json must be exactly {"all": [ {"field": ..., "op": ..., "value": ...} ]}'}

    conditions = rule_json["all"]
    if not isinstance(conditions, list) or not conditions:
        return {"rule_json": '"all" must be a list with at least one condition'}
    if len(conditions) > 20:
        return {"rule_json": "a segment can have at most 20 conditions"}

    errors = {}
    for index, condition in enumerate(conditions):
        errors.update(check_condition(f"all[{index}]", condition))
    return errors


# ------------------------------------------
# 2) turning a recipe into a database query
# ------------------------------------------

def add_latest_consent(query, purpose, granted):
    # note: JOIN each customer to the NEWEST consent row for one purpose.
    # "latest" = for every customer, the highest consent_id of that purpose (GROUP BY + MAX).
    # It is an INNER JOIN, so customers with no consent row for this purpose drop out.
    latest = (
        select(Consent.golden_id, func.max(Consent.consent_id).label("last_id"))
        .where(Consent.purpose == purpose)
        .group_by(Consent.golden_id)
        .subquery()
    )
    newest_row = aliased(Consent)
    return (
        query
        .join(latest, latest.c.golden_id == GoldenProfile.golden_id)
        .join(newest_row, newest_row.consent_id == latest.c.last_id)
        .where(newest_row.granted == granted)
    )


def build_member_query(rule_json, *columns):
    # one condition after another is added to the query, which means AND

    columns = columns or (GoldenProfile,)
    query = select(*columns).select_from(GoldenProfile)
    # rule R-07: under-18 customers are excluded from EVERY segment, count, sample and export
    # An unknown age band (NULL) is treated as an adult for now
    
    query = query.where(or_(GoldenProfile.age_band.is_(None), GoldenProfile.age_band != UNDER_18))

    for condition in rule_json["all"]:
        field, op, value = condition["field"], condition["op"], condition["value"]

        if field.startswith("consent."):
            purpose = field[len("consent."):]
            query = add_latest_consent(query, purpose, value)
        else:
            kind = FIELD_TYPES[field]
            if kind == "date":
                value = date.fromisoformat(value)
            elif kind == "text":
                value = value.strip()
            query = query.where(OPERATORS[op](getattr(GoldenProfile, field), value))

    return query


# ---------------------------------
#  3) counting, sampling, exporting
# ---------------------------------

def mask_name(name):
    # "RAVI KUMAR" -> "R*** K***": enough to recognise, not enough to identify
    if not name:
        return None
    return " ".join(word[0] + "***" for word in name.split())


def count_members(rule_json):
    query = build_member_query(rule_json, GoldenProfile.golden_id)
    return db.session.scalar(select(func.count()).select_from(query.subquery()))


def sample_members(rule_json, limit=5):
    query = build_member_query(rule_json).order_by(GoldenProfile.golden_id).limit(limit)
    return [
        {
            "golden_id": profile.golden_id,
            "name": mask_name(profile.name),
            "favourite_category": profile.favourite_category,
            "total_spend_12m": float(profile.total_spend_12m),
            "visits_12m": profile.visits_12m,
        }
        for profile in db.session.scalars(query).all()
    ]


def export_rows(rule_json, channel):
    # members of the segment who have agreed to marketing on THIS channel.
    # the query selects ONLY golden_id, so names/emails/mobiles cannot leak.
    query = build_member_query(rule_json, GoldenProfile.golden_id)
    query = add_latest_consent(query, f"marketing_{channel}", True)
    ids = db.session.scalars(query.order_by(GoldenProfile.golden_id)).all()
    return [{"golden_id": golden_id, "channel": channel} for golden_id in ids]



# "recipe checker + group finder" for segments.
#   1) validate_rule()       checks a recipe BEFORE it is saved
#   2) build_member_query()  turns the recipe into a database query (uses JOINs)
#   3) count / sample / export helpers