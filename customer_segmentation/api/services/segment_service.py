"""F-07 segment builder, F-08 refresh and export (R-04, R-06, R-07)."""
from __future__ import annotations

from flask import current_app

from app.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.extensions import db
from app.models import GoldenProfile, Segment
from api.services.identity_service import all_of
from consent.consent import all_flags, default_flags
from segments.rules import CHANNELS, marketing_eligible, rule_matches, validate_rules
from app.utils import utcnow


def get_segment(segment_id: int) -> Segment:
    seg = db.session.get(Segment, segment_id)
    if seg is None:
        raise NotFoundError(f"Unknown segment: {segment_id}")
    return seg


def members(segment: Segment, flags_map: dict | None = None) -> list[GoldenProfile]:
    """Profiles that pass every rule. Under-18s and unknown ages never qualify (R-07)."""
    flags_map = all_flags() if flags_map is None else flags_map
    min_age = current_app.config["MIN_MARKETING_AGE"]
    out = []
    for p in sorted(all_of(GoldenProfile), key=lambda p: p.golden_id):
        if not marketing_eligible(p.age_band, min_age):
            continue
        if rule_matches(p, flags_map.get(p.golden_id, default_flags()), segment.rule_json):
            out.append(p)
    return out


def refresh(segment: Segment) -> int:
    segment.member_count = len(members(segment))
    segment.last_refreshed = utcnow()
    return segment.member_count


def create_segment(name, rules, owner=None) -> Segment:
    if not isinstance(name, str) or not name.strip():
        raise UnprocessableError("name is required")
    clean = validate_rules(rules)
    if any(s.name == name.strip() for s in all_of(Segment)):
        raise ConflictError(f"A segment called '{name.strip()}' already exists")
    seg = Segment(name=name.strip(), rule_json=clean, owner=owner or "analyst", member_count=0)
    db.session.add(seg)
    db.session.flush()
    refresh(seg)
    return seg


def export_segment(segment_id: int, channel) -> dict:
    """R-06: only golden_id and channel leave the system. R-04: only people who consented."""
    seg = get_segment(segment_id)
    if channel not in CHANNELS:
        raise UnprocessableError(f"channel must be one of: {', '.join(CHANNELS)}")
    flags_map = all_flags()
    purpose = f"marketing_{channel}"
    rows = [{"golden_id": p.golden_id, "channel": channel}
            for p in members(seg, flags_map)
            if flags_map.get(p.golden_id, default_flags())[purpose]]
    if not rows:
        raise UnprocessableError(f"No member of this segment has consented to {channel}")
    return {"segment_id": seg.segment_id, "channel": channel, "count": len(rows), "members": rows}
