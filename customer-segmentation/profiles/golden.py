from collections import Counter, defaultdict
from datetime import datetime, timezone
from uuid import uuid5, NAMESPACE_URL


def record_key(record: dict) -> tuple:
    # Create a unique key for a source record

    return (
        record["source_system"],
        record["source_id"]
    )


def find_root(parent: dict, item: tuple) -> tuple:
    # Find the main identity group of a record

    if parent[item] != item:
        parent[item] = find_root(parent, parent[item])

    return parent[item]


def combine_records(records: list[dict], identity_links: list[dict]) -> list[list[dict]]:
    # Group source records that belong to the same customer

    parent = {
        record_key(record): record_key(record)
        for record in records
    }

    # Join records that have an identity link
    for link in identity_links:

        first_key = (
            link["record_1"]["source_system"],
            link["record_1"]["source_id"]
        )

        second_key = (
            link["record_2"]["source_system"],
            link["record_2"]["source_id"]
        )

        if first_key not in parent or second_key not in parent:
            continue

        first_root = find_root(parent, first_key)
        second_root = find_root(parent, second_key)

        if first_root != second_root:
            parent[second_root] = first_root

    groups = defaultdict(list)

    for record in records:
        root = find_root(parent, record_key(record))
        groups[root].append(record)

    return list(groups.values())


def generate_golden_profile(group: list[dict]) -> dict:
    # Create one unified profile from a group of source records

    # Find the most frequently occurring name
    names = Counter(
        record["name_normalized"]
        for record in group
        if record["name_normalized"]
    )

    best_name = names.most_common(1)[0][0] if names else ""

    # Find a display version of that name
    name = next(
        (
            record["name"]
            for record in group
            if record["name_normalized"] == best_name
        ),
        ""
    )

    # Prefer verified emails
    verified_emails = [
        record["email"]
        for record in group
        if record["email"] and record["email_verified"]
    ]

    all_emails = [
        record["email"]
        for record in group
        if record["email"]
    ]

    email = (
        verified_emails[0]
        if verified_emails
        else all_emails[0] if all_emails else ""
    )

    # Select the first available mobile
    mobiles = [
        record["mobile"]
        for record in group
        if record["mobile"]
    ]

    mobile = mobiles[0] if mobiles else ""

    # Read dates if the source data supplies them
    dates = [
        record["record_date"]
        for record in group
        if record.get("record_date")
    ]

    # Collect source record references
    source_records = [
        {
            "source_system": record["source_system"],
            "source_id": record["source_id"]
        }
        for record in group
    ]

    # Generate a stable Golden ID for this group
    identity_string = "|".join(
        sorted(
            f"{item['source_system']}:{item['source_id']}"
            for item in source_records
        )
    )

    golden_id = str(
        uuid5(NAMESPACE_URL, identity_string)
    )

    return {
        "golden_id": golden_id,
        "name": name,
        "email": email,
        "mobile": mobile,
        "first_seen": min(dates) if dates else None,
        "last_seen": max(dates) if dates else None,
        "total_spend_12m": sum(
            float(record.get("spend_12m", 0) or 0)
            for record in group
        ),
        "visits_12m": sum(
            int(record.get("visits_12m", 0) or 0)
            for record in group
        ),
        "favourite_category": "",
        "source_records": source_records
    }


def build_golden_profiles(
    records: list[dict],
    identity_links: list[dict]
) -> list[dict]:
    # Generate Golden Profiles from linked source records

    groups = combine_records(records, identity_links)

    profiles = [
        generate_golden_profile(group)
        for group in groups
    ]

    return profiles


def add_identity_link(
    identity_links: list[dict],
    first: dict,
    second: dict,
    match_rule: str = "manual"
) -> list[dict]:
    # Merge two source records by adding an identity link

    first_key = (
        first["source_system"],
        first["source_id"]
    )

    second_key = (
        second["source_system"],
        second["source_id"]
    )

    for link in identity_links:

        existing_first = (
            link["record_1"]["source_system"],
            link["record_1"]["source_id"]
        )

        existing_second = (
            link["record_2"]["source_system"],
            link["record_2"]["source_id"]
        )

        if {first_key, second_key} == {existing_first, existing_second}:
            raise ValueError("These records are already linked.")

    identity_links.append({
        "record_1": {
            "source_system": first["source_system"],
            "source_id": first["source_id"]
        },
        "record_2": {
            "source_system": second["source_system"],
            "source_id": second["source_id"]
        },
        "match_rule": match_rule,
        "score": 1.0
    })

    return identity_links


def remove_identity_link(
    identity_links: list[dict],
    first: dict,
    second: dict
) -> list[dict]:
    # Unmerge two source records by removing their identity link

    first_key = (
        first["source_system"],
        first["source_id"]
    )

    second_key = (
        second["source_system"],
        second["source_id"]
    )

    updated_links = []

    found = False

    for link in identity_links:

        existing_first = (
            link["record_1"]["source_system"],
            link["record_1"]["source_id"]
        )

        existing_second = (
            link["record_2"]["source_system"],
            link["record_2"]["source_id"]
        )

        if {first_key, second_key} == {existing_first, existing_second}:
            found = True
            continue

        updated_links.append(link)

    if not found:
        raise ValueError("Identity link not found.")

    return updated_links


def record_merge_audit(
    audit_history: list[dict],
    operation: str,
    first: dict,
    second: dict
) -> list[dict]:
    # Record a merge or unmerge operation

    audit_history.append({
        "operation": operation,
        "record_1": first,
        "record_2": second,
        "changed_at": datetime.now(timezone.utc).isoformat()
    })

    return audit_history