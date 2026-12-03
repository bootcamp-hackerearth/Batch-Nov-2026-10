import json

import pytest

from core.consent import ConsentManager
from core.decorators import retry
from core.exceptions import MergeError, NotFoundError, ValidationError
from core.merge import UnionFind
from core.models import GoldenProfile, RecordKey
from core.segments import Condition, ConsentCondition, FieldCondition
from core.services import Services
from core.storage import Database, JsonStorage, MemoryStorage, Session


@pytest.fixture
def svc():
    s = Services(Database())
    with open("data/sample_data.json", encoding="utf-8") as f:
        s.ingestor.run(json.load(f))
    s.resolver.run_matching()
    return s


def profile_named(svc, name):
    return next(p for p in svc.db.profiles.values() if p.name == name)


def test_golden_profiles_built(svc):
    assert len(svc.db.profiles) == 4
    priya = profile_named(svc, "priya sharma")
    assert priya.mobile == "+919876543210"
    assert priya.total_spend_12m == 12200
    assert priya.visits_12m == 13
    assert priya.favourite_category == "Apparel"


def test_review_queue_and_approve(svc):
    assert len(list(svc.resolver.pending_reviews())) == 1
    svc.resolver.resolve_review(0, approve=True)
    assert len(svc.db.profiles) == 3
    with pytest.raises(MergeError):
        svc.resolver.resolve_review(0, approve=True)        # already resolved


def test_matching_is_idempotent(svc):
    before = len(svc.db.profiles)
    summary = svc.resolver.run_matching()
    assert len(svc.db.profiles) == before and summary.created == 0


def test_unmerge_and_audit(svc):
    key = RecordKey("loyalty", "M100")
    new_gid = svc.resolver.unmerge(key)
    assert len(svc.db.profiles) == 5 and svc.db.audit[-1].action == "unmerge"
    svc.resolver.run_matching()                              # must not re-merge
    assert new_gid in svc.db.profiles
    with pytest.raises(NotFoundError):
        svc.resolver.unmerge(RecordKey("pos", "nope"))


def test_consent_withdrawal_removes_from_export(svc, tmp_path):
    gid = profile_named(svc, "priya sharma").golden_id
    svc.consent.set(gid, "marketing_email", True)
    seg = svc.segments.create("Apparel fans", [Condition.parse("favourite_category = Apparel"),
                                               Condition.parse("consent.marketing_email = true")])
    assert svc.segments.refresh(seg) == 1 and len(seg) == 1
    out = tmp_path / "e.csv"
    assert svc.exporter.export(seg.segment_id, "email", str(out)) == 1
    assert out.read_text().splitlines() == ["golden_id,channel", f"{gid},email"]
    svc.consent.set(gid, "marketing_email", False)
    assert svc.segments.refresh(seg) == 0


def test_under_18_excluded(svc):
    anita = profile_named(svc, "anita rao")
    assert not anita.marketing_eligible
    svc.consent.set(anita.golden_id, "marketing_email", True)
    seg = svc.segments.create("Big spenders", [Condition.parse("total_spend_12m >= 10000")])
    assert anita.golden_id not in [p.golden_id for p in svc.segments.members(seg)]


def test_condition_factory_and_validation():
    assert isinstance(Condition.parse("visits_12m > 3"), FieldCondition)
    assert isinstance(Condition.parse("consent.analytics = true"), ConsentCondition)
    assert str(Condition.parse("visits_12m > 3")) == "visits_12m > 3.0"
    for bad in ("nonsense", "colour = red", "visits_12m ~ 3", "consent.bogus = true"):
        with pytest.raises(ValidationError):
            Condition.parse(bad)


def test_unknown_consent_inputs_rejected(svc):
    gid = next(iter(svc.db.profiles))
    with pytest.raises(ValidationError):
        svc.consent.set(gid, "bogus", True)
    with pytest.raises(NotFoundError):
        svc.consent.set("G-9999", "analytics", True)


def test_dunder_methods(svc):
    p = profile_named(svc, "priya sharma")
    assert str(p) == "G-0001 priya sharma"
    assert sorted(svc.db.profiles.values())[0].golden_id == "G-0001"
    assert str(RecordKey("pos", "P1")) == "pos:P1"
    assert RecordKey.parse("pos:P1") == RecordKey("pos", "P1")
    assert "records=6" in repr(svc.db)
    assert len(svc.consent) == 0


def test_union_find():
    uf = UnionFind(["a", "b", "c", "d"])
    uf.union("a", "b")
    uf.union("b", "c")
    assert len(uf) == 4 and "a" in uf and "z" not in uf
    assert sorted(len(g) for g in uf.groups().values()) == [1, 3]


def test_session_saves_on_success_only():
    storage = MemoryStorage()
    with Session(storage) as db:
        db.next_golden_id()
    assert storage.load().next_golden_id() == "G-0002"
    with pytest.raises(RuntimeError):
        with Session(storage) as db:
            db.next_golden_id()
            raise RuntimeError("boom")
    assert storage.load().next_golden_id() == "G-0002"       # the failed session was not saved


def test_json_storage_roundtrip(svc, tmp_path):
    storage = JsonStorage(str(tmp_path / "s.json"))
    storage.save(svc.db)
    again = storage.load()
    assert set(again.profiles) == set(svc.db.profiles)
    assert set(again.records) == set(svc.db.records)
    assert again.review_queue[0].pair == svc.db.review_queue[0].pair


def test_retry_decorator():
    calls = []

    @retry(max_attempts=3, exceptions=(OSError,), delay=0)
    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise OSError("temporary")
        return "ok"
    assert flaky() == "ok" and len(calls) == 3
