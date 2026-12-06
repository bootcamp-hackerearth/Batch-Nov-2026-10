
from config import (
    INPUT_DIR,
    OUTPUT_DIR,
    SOURCE_RECORDS_FILE,
    IDENTITY_LINKS_FILE,
    PROBABILISTIC_MATCHES_FILE,
    GOLDEN_PROFILES_FILE,
    CONSENT_HISTORY_FILE,
    SEGMENT_DEFINITIONS_FILE
)

from storage.json_handler import load_json, save_json

from ingest.loader import load_all_sources

from matching.deterministic import find_deterministic_matches
from matching.probabilistic import find_probabilistic_matches

from profiles.golden import build_golden_profiles

from consent.consent import record_consent_change

from segmentation.segment_builder import (
    build_segment,
    preview_segment,
    save_segment
)

from export.segment_exporter import export_segment


def process_customer_data():
    records, rejected = load_all_sources(INPUT_DIR)

    save_json(SOURCE_RECORDS_FILE, records)

    print("Accepted records:", len(records))
    print("Rejected records:", len(rejected))

    for item in rejected:
        print(item)


def run_customer_matching():
    records = load_json(SOURCE_RECORDS_FILE, default=[])

    deterministic = find_deterministic_matches(records)

    probabilistic = find_probabilistic_matches(
        records,
        deterministic
    )

    # Only automatic probabilistic matches become identity links.
    automatic_matches = [
        match for match in probabilistic
        if match["decision"] == "auto_merge"
    ]

    identity_links = deterministic + automatic_matches

    save_json(IDENTITY_LINKS_FILE, identity_links)
    save_json(PROBABILISTIC_MATCHES_FILE, probabilistic)

    print("Deterministic matches:", len(deterministic))
    print("Probabilistic candidates:", len(probabilistic))
    print("Automatic probabilistic matches:", len(automatic_matches))
    print("Total identity links:", len(identity_links))


def generate_profiles():
    records = load_json(SOURCE_RECORDS_FILE, default=[])
    identity_links = load_json(IDENTITY_LINKS_FILE, default=[])

    profiles = build_golden_profiles(
        records,
        identity_links
    )

    save_json(GOLDEN_PROFILES_FILE, profiles)

    print("Golden Profiles generated:", len(profiles))


def manage_consent():
    profiles = load_json(GOLDEN_PROFILES_FILE, default=[])
    history = load_json(CONSENT_HISTORY_FILE, default=[])

    if not profiles:
        print("Generate Golden Profiles first.")
        return

    for index, profile in enumerate(profiles, start=1):
        print(
            index,
            profile["golden_id"],
            profile.get("name", "")
        )

    try:
        selected = int(input("Select customer number: ")) - 1
        profile = profiles[selected]
    except (ValueError, IndexError):
        print("Invalid customer selection.")
        return

    purpose = input(
        "Purpose (marketing_email / marketing_sms / "
        "marketing_whatsapp / analytics): "
    ).strip()

    answer = input("Grant consent? (yes/no): ").strip().lower()

    if answer not in {"yes", "no"}:
        print("Please enter yes or no.")
        return

    source = input("Consent source: ").strip()

    try:
        record_consent_change(
            history,
            profile["golden_id"],
            purpose,
            answer == "yes",
            source
        )

        save_json(CONSENT_HISTORY_FILE, history)

        print("Consent history updated.")

    except ValueError as error:
        print("Error:", error)


def build_customer_segment():
    profiles = load_json(GOLDEN_PROFILES_FILE, default=[])
    history = load_json(CONSENT_HISTORY_FILE, default=[])
    segments = load_json(SEGMENT_DEFINITIONS_FILE, default=[])

    name = input("Segment name: ").strip()
    description = input("Description: ").strip()

    print(
        "Allowed fields:",
        "total_spend_12m, visits_12m, favourite_category,",
        "source_count, has_email, has_mobile, age_band"
    )

    field = input("Field: ").strip()
    operator = input("Operator (eq/gte/lte): ").strip()

    raw_value = input("Expected value: ").strip()

    try:
        if raw_value.lower() in {"true", "false"}:
            value = raw_value.lower() == "true"
        elif field in {"total_spend_12m", "visits_12m", "source_count"}:
            value = float(raw_value)
            if field in {"visits_12m", "source_count"}:
                value = int(value)
        else:
            value = raw_value

        channel = input(
            "Marketing channel (email/sms/whatsapp), "
            "or press Enter for none: "
        ).strip().lower()

        segment = {
            "name": name,
            "description": description,
            "conditions": [
                {
                    "field": field,
                    "operator": operator,
                    "value": value
                }
            ]
        }

        if channel:
            segment["channel"] = channel

        matches = build_segment(
            profiles,
            segment,
            history
        )

        print("Matching customers:", len(matches))
        print("Masked preview:")

        for customer in preview_segment(
            profiles,
            segment,
            history
        ):
            print(customer)

        confirmation = input("Save this segment? (yes/no): ").strip().lower()

        if confirmation == "yes":
            save_segment(segments, segment)
            save_json(SEGMENT_DEFINITIONS_FILE, segments)
            print("Segment saved.")

    except (ValueError, KeyError) as error:
        print("Could not build segment:", error)


def refresh_and_export():
    profiles = load_json(GOLDEN_PROFILES_FILE, default=[])
    history = load_json(CONSENT_HISTORY_FILE, default=[])
    segments = load_json(SEGMENT_DEFINITIONS_FILE, default=[])

    if not segments:
        print("No saved segments. Build a segment first.")
        return

    for index, segment in enumerate(segments, start=1):
        print(index, segment["name"])

    try:
        selected = int(input("Select segment number: ")) - 1
        segment = segments[selected]

        output_file = export_segment(
            profiles,
            segment,
            history,
            OUTPUT_DIR
        )

        print("Export completed:", output_file)

    except (ValueError, IndexError) as error:
        print("Could not export segment:", error)


def main():
    while True:
        print("\n========== CUSTOMER SEGMENTATION ==========")
        print("1. Process Customer Data")
        print("2. Run Customer Matching")
        print("3. Generate Golden Profiles")
        print("4. Manage Customer Consent")
        print("5. Build Customer Segments")
        print("6. Refresh & Export Segments")
        print("0. Exit")

        choice = input("\nChoose an option: ").strip()

        try:
            if choice == "1":
                process_customer_data()

            elif choice == "2":
                run_customer_matching()

            elif choice == "3":
                generate_profiles()

            elif choice == "4":
                manage_consent()

            elif choice == "5":
                build_customer_segment()

            elif choice == "6":
                refresh_and_export()

            elif choice == "0":
                print("Exiting Customer Segmentation. Goodbye!")
                break

            else:
                print("Invalid option. Please try again.")

        except (FileNotFoundError, ValueError, KeyError) as error:
            print("Operation could not be completed:", error)


if __name__ == "__main__":
    main()