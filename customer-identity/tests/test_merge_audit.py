import pytest
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.extensions import db
from app.models import MergeAudit


@pytest.fixture
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


def test_save_merge_audit_row(app):
    refs = [{"source_system": "pos", "source_id": "1"}]
    db.session.add(MergeAudit(action="merge", golden_id="g-1",
                              source_refs=refs, performed_by="system"))
    db.session.commit()

    saved = MergeAudit.query.first()
    assert len(saved.id) == 36
    assert saved.source_refs == refs          # list in, list out
    assert saved.performed_at is not None


def test_unknown_action_rejected(app):
    db.session.add(MergeAudit(action="explode", golden_id="g-1",
                              source_refs=[], performed_by="system"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_performed_by_is_required(app):
    db.session.add(MergeAudit(action="unmerge", golden_id="g-1", source_refs=[]))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


# tests for the merge_audit table (temporary SQLite database)