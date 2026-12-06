from config import (
    GOLDEN_PROFILES_FILE,
    CONSENT_HISTORY_FILE,
    SEGMENT_DEFINITIONS_FILE,
    OUTPUT_DIR
)

from storage.json_handler import load_json

from export.segment_exporter import (
    refresh_segment,
    export_segment
)


# Load the latest application data.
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


# Find the email marketing segment.
email_segment = next(
    (
        segment
        for segment in saved_segments
        if segment["name"] == "Email Reachable Customers"
    ),
    None
)

if email_segment is None:
    raise ValueError(
        "Email Reachable Customers segment not found. "
        "Run demo_segmentation first."
    )


# Refresh the segment.
refreshed_profiles = refresh_segment(
    golden_profiles,
    email_segment,
    consent_history
)

print("\n--- SEGMENT REFRESH ---")
print("Segment:", email_segment["name"])
print("Eligible customers:", len(refreshed_profiles))


# Export the refreshed segment.
output_file = export_segment(
    golden_profiles,
    email_segment,
    consent_history,
    OUTPUT_DIR
)

print("\n--- SEGMENT EXPORT ---")
print("Export file:", output_file)
print("Exported customers:", len(refreshed_profiles))


# Read the CSV back to verify its contents.
import csv

with output_file.open(
    "r",
    newline="",
    encoding="utf-8"
) as file:

    reader = csv.DictReader(file)

    print("Export columns:", reader.fieldnames)

    for row in reader:
        print(row)