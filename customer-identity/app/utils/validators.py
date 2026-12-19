# validators check the data BEFORE it goes near the database.
# Each function returns a dict of errors: field name -> message.
# An empty dict {} means "all good".
# Later the endpoints will send these errors back with status 422.

ALLOWED_PURPOSES = ("marketing_email", "marketing_sms", "marketing_whatsapp", "analytics")
ALLOWED_SOURCES = ("store", "web", "app", "call_centre")


def validate_consent_data(data):
    # body must be a JSON object like {"purpose": ..., "granted": ..., "source": ...}
    if not isinstance(data, dict):
        return {"body": "request body must be a JSON object"}

    errors = {}

    purpose = data.get("purpose")
    if purpose is None:
        errors["purpose"] = "purpose is required"
    elif purpose not in ALLOWED_PURPOSES:
        errors["purpose"] = "purpose must be one of: " + ", ".join(ALLOWED_PURPOSES)

    # granted must be real true/false, not the text "yes" or the number 1
    if "granted" not in data:
        errors["granted"] = "granted is required"
    elif not isinstance(data["granted"], bool):
        errors["granted"] = "granted must be true or false"

    source = data.get("source")
    if source is None:
        errors["source"] = "source is required"
    elif source not in ALLOWED_SOURCES:
        errors["source"] = "source must be one of: " + ", ".join(ALLOWED_SOURCES)

    return errors


def validate_segment_data(data):
    # body should look like {"name": "...", "rule_json": {...}}
    if not isinstance(data, dict):
        return {"body": "request body must be a JSON object"}

    errors = {}

    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        errors["name"] = "name is required"
    elif len(name) > 150:
        errors["name"] = "name must be 150 characters or fewer"

    if "rule_json" not in data:
        errors["rule_json"] = "rule_json is required"
    elif not isinstance(data["rule_json"], dict):
        errors["rule_json"] = "rule_json must be a JSON object"
    elif not data["rule_json"]:
        errors["rule_json"] = "rule_json must not be empty"

    return errors


ALLOWED_DECISIONS = ("merge", "keep_separate")

def validate_decision_data(data):
    # body should look like {"decision": "merge", "reviewer": "priya"}
    if not isinstance(data, dict):
        return {"body": "request body must be a JSON object"}

    errors = {}

    decision = data.get("decision")
    if decision is None:
        errors["decision"] = "decision is required"
    elif decision not in ALLOWED_DECISIONS:
        errors["decision"] = "decision must be one of: " + ", ".join(ALLOWED_DECISIONS)

    reviewer = data.get("reviewer")
    if not isinstance(reviewer, str) or not reviewer.strip():
        errors["reviewer"] = "reviewer is required"
    elif len(reviewer) > 100:
        errors["reviewer"] = "reviewer must be 100 characters or fewer"

    return errors


SOURCE_SYSTEMS = ("pos", "ecom", "loyalty")


def validate_unmerge_data(data):
    # body: {"source_system": "ecom", "source_id": "E1", "reason": "different person"}
    
    if not isinstance(data, dict):
        return {"body": "request body must be a JSON object"}

    errors = {}

    source_system = data.get("source_system")
    if source_system is None:
        errors["source_system"] = "source_system is required"
    elif source_system not in SOURCE_SYSTEMS:
        errors["source_system"] = "source_system must be one of: " + ", ".join(SOURCE_SYSTEMS)

    source_id = data.get("source_id")
    if not isinstance(source_id, str) or not source_id.strip():
        errors["source_id"] = "source_id is required"

    reason = data.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        errors["reason"] = "reason is required"
    elif len(reason) > 255:
        errors["reason"] = "reason must be 255 characters or fewer"


    if "performed_by" in data:
        performed_by = data["performed_by"]
        if not isinstance(performed_by, str) or not performed_by.strip():
            errors["performed_by"] = "performed_by must be a non-empty text"
        elif len(performed_by) > 100:
            errors["performed_by"] = "performed_by must be 100 characters or fewer"

    return errors


ALLOWED_CHANNELS = ("email", "sms", "whatsapp")


def validate_export_data(data):
    # body should look like {"channel": "email"}
    if not isinstance(data, dict):
        return {"body": "request body must be a JSON object"}

    errors = {}

    channel = data.get("channel")
    if channel is None:
        errors["channel"] = "channel is required"
    elif channel not in ALLOWED_CHANNELS:
        errors["channel"] = "channel must be one of: " + ", ".join(ALLOWED_CHANNELS)

    return errors