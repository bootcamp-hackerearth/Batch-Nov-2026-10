from config import (
    GOLDEN_PROFILES_FILE,
    CONSENT_HISTORY_FILE,
    SEGMENT_DEFINITIONS_FILE,
    OUTPUT_DIR
)

from storage.json_handler import load_json, save_json

from consent.consent import record_consent_change

from export.segment_exporter import export_segment


profiles = load_json(GOLDEN_PROFILES_FILE, default=[])
history = load_json(CONSENT_HISTORY_FILE, default=[])
segments = load_json(SEGMENT_DEFINITIONS_FILE, default=[])

segment = next(
    item for item in segments
    if item["name"] == "Email Reachable Customers"
)

# Select a currently eligible customer.
from consent.consent import get_eligible_profiles

eligible = get_eligible_profiles(
    profiles,
    history,
    "email"
)

if not eligible:
    raise ValueError("No eligible email customers available for this test.")

customer = eligible[0]

print("Eligible before withdrawal:", len(eligible))

# Withdraw email marketing consent.
record_consent_change(
    history,
    customer["golden_id"],
    "marketing_email",
    False,
    "Withdrawal test"
)

save_json(CONSENT_HISTORY_FILE, history)

# Export after withdrawal.
output_file = export_segment(
    profiles,
    segment,
    history,
    OUTPUT_DIR
)

remaining = []

import csv

with output_file.open(
    "r",
    newline="",
    encoding="utf-8"
) as file:
    remaining = list(csv.DictReader(file))

print("Eligible after withdrawal:", len(remaining))

# Restore consent after the demonstration.
record_consent_change(
    history,
    customer["golden_id"],
    "marketing_email",
    True,
    "Restore after withdrawal test"
)

save_json(CONSENT_HISTORY_FILE, history)

print("Consent restored after test.")