from itertools import combinations


def find_deterministic_matches(records: list[dict]) -> list[dict]:
    # Find records that match using verified email or mobile

    matches = []

    for first, second in combinations(records, 2):

        # Check for a verified email match
        email_match = (
            first["email"]
            and first["email"] == second["email"]
            and first["email_verified"]
            and second["email_verified"]
        )

        # Check for a normalised mobile match
        mobile_match = (
            first["mobile"]
            and first["mobile"] == second["mobile"]
        )

        if email_match or mobile_match:

            match_rule = "email" if email_match else "mobile"

            matches.append({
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

    return matches