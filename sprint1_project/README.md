# RET-CP-04 Customer Segmentation & Profiling (Sprint 1, OOP CLI)

Links the same shopper across POS, e-commerce and loyalty data into one golden profile,
tracks consent, builds segments and exports consented audiences (golden_id + channel only).

## Run
    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    python main.py            # menu: 1 -> 2 -> 4 -> 5 -> 6 -> 9
    python main.py --refresh  # daily job, cron 30 21 * * * = 03:00 IST
    pytest -v

## Where each Python concept is used
| Concept | Where |
|---|---|
| Classes, objects, encapsulation | every module; `Services`, `IdentityResolver`, `ConsentManager`, `SegmentService` |
| Properties | `SourceRecord.key`, `GoldenProfile.marketing_eligible`, `ReviewItem.pair` |
| @classmethod / @staticmethod | `Normaliser.mobile / email`, `RecordKey.parse`, `Condition.from_dict / parse` |
| Abstraction (ABC) | `Storage`, `Matcher`, `SourceAdapter`, `Condition` |
| Inheritance + overriding | `JsonStorage / MemoryStorage`, `Deterministic / ProbabilisticMatcher`, `Pos / Ecommerce / LoyaltyAdapter`, `FieldCondition / ConsentCondition` |
| Polymorphism | `MatchEngine` runs any `Matcher`; `Session` works with any `Storage` |
| Dunder methods | `__str__ __repr__ __lt__ __len__ __iter__ __contains__ __enter__ __exit__` |
| Decorators / closures | `@timed`, `@retry(max_attempts)` in `core/decorators.py` |
| Generators | `Ingestor.iter_records`, `MatchEngine.candidate_pairs`, `SegmentService.members` |
| Context manager | `Session` (load, run, save only on success) |
| Custom exceptions | `RetError` -> `ValidationError / NotFoundError / MergeError / StorageError` |
| Type hints | all modules |
| Data structures | dict (records, links, profiles), set (`no_merge`, seen pairs), list (consents, audit), Counter, defaultdict, namedtuple (`RecordKey`, `MatchResult`), Enum (`Decision`), disjoint-set (`UnionFind`) |
