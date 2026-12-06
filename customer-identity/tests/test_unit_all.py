"""Additional unit tests covering ingestion, probabilistic review, export, and storage."""

import inspect
from datetime import date, datetime, timedelta, timezone

import pytest

import config
from golden.merge import merge_records
from golden.recalc import recalculate_golden_profile
from golden.unmerge import UnmergeError, unmerge_record
from ingest.normalise import ingest_batch, iter_ingest_records, normalise_mobile
from matching.deterministic import DeterministicMatcher
from matching.probabilistic import ProbabilisticMatcher
from matching.scoring import iter_candidates
from models import GoldenProfile, SourceRecord
from segments.export import EmptyExportError, export_segment, iter_export_records
from segments.rules import preview_segment


def test_config_defaults() -> None:
    assert config.MATCH_AUTO_THRESHOLD == 0.90
    assert config.MATCH_REVIEW_THRESHOLD == 0.70
    assert config.NAME_SIM_MIN == 0.85
    assert config.REVIEW_AUTO_CLOSE_DAYS == 30
    assert config.MIN_MARKETING_AGE == 18
    assert config.DEFAULT_COUNTRY_CODE == "+91"


def test_short_mobile_rejected() -> None:
    with pytest.raises(ValueError):
        normalise_mobile("98765")


def test_ingest_three_sources() -> None:
    pos_ok, pos_bad = ingest_batch("pos", [{"source_id": "P1", "mobile": "9876543210", "name": "A"}, {"source_id": "P2", "mobile": "123"}])
    ecom_ok, _ = ingest_batch("ecom", [{"account_id": "E1", "email": "A@B.COM", "name": "B"}])
    loy_ok, _ = ingest_batch("loyalty", [{"member_id": "L1", "mobile_hash": "hash123"}])
    assert len(pos_ok) == 1 and len(pos_bad) == 1
    assert ecom_ok[0].email_norm == "a@b.com"
    assert loy_ok[0].source_id == "L1"


def test_probabilistic_review_and_auto_close() -> None:
    matcher = ProbabilisticMatcher()
    r1 = SourceRecord("pos", "P1", name_norm="Rohan Mehta", postcode="560001")
    r2 = SourceRecord("ecom", "E1", name_norm="Rohan Mehtaa", postcode="560001")
    res = matcher.score_pair(r1, r2, address_a="12 MG Rd", address_b="12 MG Rd")
    assert res is not None and res[1] == "review"
    item = next(iter(matcher.review_queue.values()))
    closed = matcher.auto_close_expired(now=item.created_at + timedelta(days=31))
    assert len(closed) == 1 and closed[0].status == "auto_closed"


def test_recalc_and_unmerge_only_link_guard() -> None:
    rec = SourceRecord("pos", "P1", mobile_norm="+919876543210", name_norm="Ananya Rao")
    prof, links, _ = merge_records([rec], match_rule="manual")
    assert recalculate_golden_profile(prof.golden_id, [rec], as_of_date=date(2026, 12, 1)).name == "ANANYA RAO"
    with pytest.raises(UnmergeError):
        unmerge_record(prof.golden_id, "pos", "P1", [rec], links)


def test_preview_masks_names_and_empty_export_raises() -> None:
    profiles = [GoldenProfile(golden_id="g1", name="Ananya Rao", total_spend_12m=12000, favourite_category="Apparel")]
    count, samples = preview_segment(
        {"logic": "AND", "conditions": [{"field": "total_spend_12m", "op": ">=", "value": 10000}]},
        profiles,
        {"g1": {"marketing_email": True}},
    )
    assert count == 1 and samples[0]["name_masked"] == "A***** R**"

    with pytest.raises(EmptyExportError):
        export_segment("s1", {"g1"}, "email", {"g1": {"marketing_email": False}})


def test_generators_stream_data() -> None:
    rows = [
        {"source_id": "P1", "mobile": "9876543210", "name": "Ananya", "postcode": "560001"},
        {"source_id": "P2", "mobile": "123", "name": "Bad"},
    ]

    ingest_gen = iter_ingest_records("pos", rows)
    assert inspect.isgenerator(ingest_gen)
    loaded = list(ingest_gen)
    assert len(loaded) == 1 and loaded[0].mobile_norm == "+919876543210"

    target = SourceRecord("ecom", "E1", postcode="560001", name_norm="Ananya")
    cand_gen = iter_candidates(target, loaded)
    assert inspect.isgenerator(cand_gen)
    assert len(list(cand_gen)) == 1

    export_gen = iter_export_records(["g1", "g2"], "email", {"g1": {"marketing_email": True}})
    assert inspect.isgenerator(export_gen)
    assert list(export_gen) == [{"golden_id": "g1", "channel": "email"}]


def test_matcher_inheritance_and_fixture(sample_pos_record: SourceRecord) -> None:
    det = DeterministicMatcher()
    prob = ProbabilisticMatcher()
    assert det.summary() == "Matcher(deterministic)"
    assert prob.summary() == "Matcher(probabilistic)"
    profiles, _ = det.resolve_all([sample_pos_record])
    assert len(profiles) == 1 and profiles[0].name == "ANANYA RAO"