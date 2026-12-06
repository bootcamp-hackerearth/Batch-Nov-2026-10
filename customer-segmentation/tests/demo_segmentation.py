from config import (
    GOLDEN_PROFILES_FILE,
    CONSENT_HISTORY_FILE,
    SEGMENT_DEFINITIONS_FILE
)

from storage.json_handler import load_json, save_json

from segmentation.segment_builder import (
    build_segment,
    preview_segment,
    save_segment
)


# Load existing data.
golden_profiles = load_json(
    GOLDEN_PROFILES_FILE,
    default=[]
)

consent_history = load_json(
    CONSENT_HISTORY_FILE,
    default=[]
)

saved_segments = load_json(
    SEGMENT_DEFINITIONS_FILE,
    default=[]
)


# Define our first segment.
multi_source_segment = {
    "name": "Multi-source Customers",
    "description": "Customers connected to at least two source records.",
    "conditions": [
        {
            "field": "source_count",
            "operator": "gte",
            "value": 2
        }
    ]
}


# Define our second segment.
email_reachable_segment = {
    "name": "Email Reachable Customers",
    "description": "Customers with an email address and email marketing consent.",
    "conditions": [
        {
            "field": "has_email",
            "operator": "eq",
            "value": True
        }
    ],
    "channel": "email"
}


# Build and preview the first segment.
print("\n--- MULTI-SOURCE CUSTOMERS ---")

multi_source_matches = build_segment(
    golden_profiles,
    multi_source_segment,
    consent_history
)

print("Matching customers:", len(multi_source_matches))

print("Preview:")
for customer in preview_segment(
    golden_profiles,
    multi_source_segment,
    consent_history
):
    print(customer)


# Build and preview the second segment.
print("\n--- EMAIL REACHABLE CUSTOMERS ---")

email_matches = build_segment(
    golden_profiles,
    email_reachable_segment,
    consent_history
)

print("Matching customers:", len(email_matches))

print("Preview:")
for customer in preview_segment(
    golden_profiles,
    email_reachable_segment,
    consent_history
):
    print(customer)


# Save both segment definitions.
for segment in [
    multi_source_segment,
    email_reachable_segment
]:
    try:
        save_segment(saved_segments, segment)
        print(f"Saved segment: {segment['name']}")

    except ValueError as error:
        print(error)


save_json(SEGMENT_DEFINITIONS_FILE, saved_segments)

print("\nSegment definitions saved successfully.")