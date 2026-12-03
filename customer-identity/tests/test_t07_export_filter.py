from uuid import uuid4

import pytest

from consent.consent import record_consent_change
from datetime import datetime
from segments.export import (CHANNELS, EXPORT_COLUMNS, ExportColumnError, ExportResult,
                             check_export_columns, export_segment, write_export_csv)


@pytest.fixture
def hundred_members():
    members = [uuid4() for _ in range(100)]
    history = []
    for i, gid in enumerate(members):
        record_consent_change(history, gid, "marketing_email", i >= 30, "web", datetime(2026, 11, 1))
    return members, history


def test_t07_export_filter(hundred_members):
    members, history = hundred_members
    out = export_segment(members, "email", history)
    assert out.count == 70
    assert list(out.rows[0]) == EXPORT_COLUMNS
    assert all(row["channel"] == "email" for row in out.rows)


def test_export_fails_when_consent_removes_everyone(hundred_members):
    members, history = hundred_members
    with pytest.raises(ValueError, match="removes everyone"):
        export_segment(members, "whatsapp", history)


def test_export_rejects_unknown_channel(hundred_members):
    members, history = hundred_members
    with pytest.raises(ValueError):
        export_segment(members, "fax", history)


def test_channels_constant():
    assert CHANNELS == {"email", "sms", "whatsapp"}


def test_write_export_csv_has_only_allowed_columns(hundred_members, tmp_path):
    members, history = hundred_members
    out = export_segment(members, "email", history)
    path = tmp_path / "export.csv"
    write_export_csv(out, str(path))
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "golden_id,channel"
    assert len(lines) == 71


def test_r06_extra_column_is_rejected(tmp_path):
    bad = ExportResult(uuid4(), "email", [{"golden_id": "x", "channel": "email", "email": "a@b.com"}])
    path = tmp_path / "export.csv"
    with pytest.raises(ExportColumnError):
        write_export_csv(bad, str(path))
    assert not path.exists()


def test_check_export_columns_accepts_good_rows():
    check_export_columns([{"golden_id": "x", "channel": "email"}])