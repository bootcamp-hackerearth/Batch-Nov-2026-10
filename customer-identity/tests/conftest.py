"""Pytest configuration and shared fixtures for RET-CP-04."""

import sys
from pathlib import Path

import pytest

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from models import SourceRecord


@pytest.fixture
def sample_pos_record() -> SourceRecord:
    """Shared POS SourceRecord fixture for unit tests."""
    return SourceRecord(
        source_system="pos",
        source_id="POS-FIX-1",
        mobile_norm="+919876543210",
        email_norm="ananya@shop.in",
        email_verified=True,
        name_norm="Ananya Rao",
        postcode="560001",
    )
