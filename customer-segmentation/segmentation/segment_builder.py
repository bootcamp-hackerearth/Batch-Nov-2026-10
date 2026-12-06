from consent.consent import is_marketing_eligible


# Only these profile fields are allowed in segment conditions.
ALLOWED_FIELDS = {
    "total_spend_12m",
    "visits_12m",
    "favourite_category",
    "source_count",
    "has_email",
    "has_mobile",
    "age_band"
}

# Supported comparison operations.
ALLOWED_OPERATORS = {
    "eq",
    "gte",
    "lte"
}


def get_profile_value(profile: dict, field: str):
    # Get a value from a Golden Profile

    if field == "source_count":
        return len(profile.get("source_records", []))

    if field == "has_email":
        return bool(profile.get("email"))

    if field == "has_mobile":
        return bool(profile.get("mobile"))

    return profile.get(field)


def matches_condition(profile: dict, condition: dict) -> bool:
    # Check whether one profile satisfies one condition

    field = condition["field"]
    operator = condition["operator"]
    expected_value = condition["value"]

    if field not in ALLOWED_FIELDS:
        raise ValueError(f"Field is not allowed: {field}")

    if operator not in ALLOWED_OPERATORS:
        raise ValueError(f"Operator is not allowed: {operator}")

    actual_value = get_profile_value(profile, field)

    if actual_value is None:
        return False

    if operator == "eq":
        return actual_value == expected_value

    if operator == "gte":
        return actual_value >= expected_value

    if operator == "lte":
        return actual_value <= expected_value

    return False


def matches_segment(profile: dict, segment: dict) -> bool:
    # Check whether a profile satisfies all segment conditions

    conditions = segment.get("conditions", [])

    if not conditions:
        raise ValueError("A segment must contain at least one condition.")

    for condition in conditions:
        if not matches_condition(profile, condition):
            return False

    return True


def build_segment(
    profiles: list[dict],
    segment: dict,
    consent_history: list[dict]
) -> list[dict]:
    # Find all profiles that satisfy the segment conditions

    matching_profiles = []

    for profile in profiles:

        if not matches_segment(profile, segment):
            continue

        channel = segment.get("channel")

        # If the segment targets a marketing channel,
        # check whether the customer has given consent.
        if channel:
            if not is_marketing_eligible(
                profile,
                consent_history,
                channel
            ):
                continue

        matching_profiles.append(profile)

    return matching_profiles


def preview_segment(
    profiles: list[dict],
    segment: dict,
    consent_history: list[dict]
) -> list[dict]:
    # Return up to five masked customer profiles

    matching_profiles = build_segment(
        profiles,
        segment,
        consent_history
    )

    preview = []

    for profile in matching_profiles[:5]:
        preview.append({
            "golden_id": profile["golden_id"][:8] + "...",
            "source_count": len(profile.get("source_records", [])),
            "has_email": bool(profile.get("email")),
            "has_mobile": bool(profile.get("mobile"))
        })

    return preview


def save_segment(
    segments: list[dict],
    segment: dict
) -> list[dict]:
    # Save a segment definition without duplicating its name

    name = segment.get("name", "").strip()

    if not name:
        raise ValueError("Segment name is required.")

    if any(
        existing.get("name", "").lower() == name.lower()
        for existing in segments
    ):
        raise ValueError("A segment with this name already exists.")

    # Validate the conditions before saving.
    if not segment.get("conditions"):
        raise ValueError("A segment must contain at least one condition.")

    for condition in segment["conditions"]:
        field = condition["field"]
        operator = condition["operator"]

        if field not in ALLOWED_FIELDS:
            raise ValueError(f"Field is not allowed: {field}")

        if operator not in ALLOWED_OPERATORS:
            raise ValueError(f"Operator is not allowed: {operator}")

    channel = segment.get("channel")

    if channel and channel not in {"email", "sms", "whatsapp"}:
        raise ValueError(f"Unknown marketing channel: {channel}")

    segments.append(segment)

    return segments