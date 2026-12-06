import csv

from ingest.normalise import normalise_mobile
from matching.deterministic import find_deterministic_matches
from matching.probabilistic import match_decision
from profiles.golden import (
    build_golden_profiles,
    remove_identity_link
)
from consent.consent import (
    record_consent_change,
    has_consent,
    is_marketing_eligible
)
from segmentation.segment_builder import build_segment
from export.segment_exporter import export_segment


# --------------------------------------------------
# T-01: Indian mobile number normalisation
# --------------------------------------------------

def test_mobile_normalisation():
    assert normalise_mobile("098765 43210") == "+919876543210"


# --------------------------------------------------
# T-02: Same verified email should match
# --------------------------------------------------

def test_verified_email_matching():
    records = [
        {
            "source_system": "POS",
            "source_id": "POS001",
            "email": "arun@example.com",
            "email_verified": True,
            "mobile": "",
        },
        {
            "source_system": "ECOMMERCE",
            "source_id": "ECOM001",
            "email": "arun@example.com",
            "email_verified": True,
            "mobile": "",
        }
    ]

    matches = find_deterministic_matches(records)

    assert len(matches) == 1
    assert matches[0]["match_rule"] == "email"


# --------------------------------------------------
# T-03: Same name alone must NOT match
# --------------------------------------------------

def test_name_alone_does_not_match():
    records = [
        {
            "source_system": "POS",
            "source_id": "POS001",
            "name": "Arun Kumar",
            "email": "",
            "email_verified": False,
            "mobile": "+919876543210",
        },
        {
            "source_system": "ECOMMERCE",
            "source_id": "ECOM001",
            "name": "Arun Kumar",
            "email": "",
            "email_verified": False,
            "mobile": "+919876543211",
        }
    ]

    matches = find_deterministic_matches(records)

    assert matches == []


# --------------------------------------------------
# T-04: Probabilistic matching thresholds
# --------------------------------------------------

def test_probabilistic_thresholds():
    assert match_decision(0.92) == "auto_merge"
    assert match_decision(0.80) == "review"
    assert match_decision(0.60) == "no_action"


# --------------------------------------------------
# T-05: Unmerge should separate profiles
# --------------------------------------------------

def test_unmerge_separates_profiles():
    records = [
        {
            "source_system": "POS",
            "source_id": "POS001",
            "name": "Arun",
            "name_normalized": "arun",
            "email": "",
            "email_verified": False,
            "mobile": "+919876543210",
        },
        {
            "source_system": "ECOMMERCE",
            "source_id": "ECOM001",
            "name": "Arun",
            "name_normalized": "arun",
            "email": "",
            "email_verified": False,
            "mobile": "+919876543210",
        }
    ]

    links = [
        {
            "record_1": {
                "source_system": "POS",
                "source_id": "POS001"
            },
            "record_2": {
                "source_system": "ECOMMERCE",
                "source_id": "ECOM001"
            },
            "match_rule": "mobile",
            "score": 1.0
        }
    ]

    profiles_before = build_golden_profiles(records, links)

    assert len(profiles_before) == 1

    updated_links = remove_identity_link(
        links,
        records[0],
        records[1]
    )

    profiles_after = build_golden_profiles(
        records,
        updated_links
    )

    assert len(profiles_after) == 2


# --------------------------------------------------
# T-06: Consent withdrawal must affect eligibility
# --------------------------------------------------

def test_consent_withdrawal():
    history = []
    golden_id = "customer-001"

    record_consent_change(
        history,
        golden_id,
        "marketing_email",
        True,
        "Test"
    )

    assert has_consent(
        history,
        golden_id,
        "marketing_email"
    ) is True

    record_consent_change(
        history,
        golden_id,
        "marketing_email",
        False,
        "Withdrawal test"
    )

    assert has_consent(
        history,
        golden_id,
        "marketing_email"
    ) is False


# --------------------------------------------------
# T-07: Only customers with email consent are eligible
# --------------------------------------------------

def test_email_export_eligibility(tmp_path):
    profiles = []
    history = []

    for number in range(100):
        golden_id = f"customer-{number}"

        profiles.append({
            "golden_id": golden_id,
            "email": f"customer{number}@example.com",
            "mobile": "",
            "age_band": "adult",
            "source_records": [
                {
                    "source_system": "POS",
                    "source_id": f"POS{number}"
                }
            ]
        })

        record_consent_change(
            history,
            golden_id,
            "marketing_email",
            number >= 30,
            "Test"
        )

    segment = {
        "name": "Email Customers Test",
        "conditions": [
            {
                "field": "has_email",
                "operator": "eq",
                "value": True
            }
        ],
        "channel": "email"
    }

    output_file = export_segment(
        profiles,
        segment,
        history,
        tmp_path
    )

    with output_file.open(
        "r",
        newline="",
        encoding="utf-8"
    ) as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 70
    assert set(rows[0].keys()) == {"golden_id", "channel"}


# --------------------------------------------------
# T-08: Under-18 customers must not enter marketing
# --------------------------------------------------

def test_under_18_marketing_exclusion():
    history = []

    profile = {
        "golden_id": "young-customer",
        "email": "young@example.com",
        "mobile": "",
        "age_band": "under_18",
        "source_records": []
    }

    record_consent_change(
        history,
        "young-customer",
        "marketing_email",
        True,
        "Test"
    )

    assert is_marketing_eligible(
        profile,
        history,
        "email"
    ) is False

    segment = {
        "name": "Young Customer Test",
        "conditions": [
            {
                "field": "has_email",
                "operator": "eq",
                "value": True
            }
        ],
        "channel": "email"
    }

    matches = build_segment(
        [profile],
        segment,
        history
    )

    assert matches == []