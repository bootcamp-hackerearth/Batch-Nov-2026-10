from datetime import datetime, timezone


# Allowed consent purposes
CONSENT_PURPOSES = {
    "marketing_email",
    "marketing_sms",
    "marketing_whatsapp",
    "analytics"
}


# Marketing channels and their corresponding consent purposes
MARKETING_CHANNELS = {
    "email": "marketing_email",
    "sms": "marketing_sms",
    "whatsapp": "marketing_whatsapp"
}


def current_consent(
    history: list[dict],
    golden_id: str
) -> dict:
    # Get the latest consent status of a customer

    # Initially, all permissions are false
    status = {
        purpose: False
        for purpose in CONSENT_PURPOSES
    }

    # Read consent history for this customer
    for entry in history:

        if entry["golden_id"] == golden_id:

            status[entry["purpose"]] = entry["granted"]

    return status


def record_consent_change(
    history: list[dict],
    golden_id: str,
    purpose: str,
    granted: bool,
    source: str
) -> list[dict]:
    # Record a new consent decision

    if purpose not in CONSENT_PURPOSES:
        raise ValueError(f"Unknown consent purpose: {purpose}")

    if not isinstance(granted, bool):
        raise ValueError("Consent must be True or False")

    if not golden_id.strip():
        raise ValueError("Golden ID is required")

    if not source.strip():
        raise ValueError("Consent source is required")

    history.append({
        "golden_id": golden_id,
        "purpose": purpose,
        "granted": granted,
        "source": source,
        "changed_at": datetime.now(timezone.utc).isoformat()
    })

    return history


def has_consent(
    history: list[dict],
    golden_id: str,
    purpose: str
) -> bool:
    # Check whether a customer currently has consent

    if purpose not in CONSENT_PURPOSES:
        raise ValueError(f"Unknown consent purpose: {purpose}")

    return current_consent(history, golden_id)[purpose]


def is_marketing_eligible(
    profile: dict,
    history: list[dict],
    channel: str
) -> bool:
    # Check whether a customer can receive marketing messages

    if channel not in MARKETING_CHANNELS:
        raise ValueError(f"Unknown marketing channel: {channel}")

    # Exclude customers known to be under 18
    if profile.get("age_band") == "under_18":
        return False

    golden_id = profile["golden_id"]

    purpose = MARKETING_CHANNELS[channel]

    return has_consent(
        history,
        golden_id,
        purpose
    )


def get_eligible_profiles(
    profiles: list[dict],
    history: list[dict],
    channel: str
) -> list[dict]:
    # return profiles eligible for a marketing channel

    return [
        profile
        for profile in profiles
        if is_marketing_eligible(
            profile,
            history,
            channel
        )
    ]