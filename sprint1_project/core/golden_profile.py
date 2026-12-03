"""F-05 Golden profile builder."""
from __future__ import annotations

from collections import Counter
from typing import Callable

from core.models import GoldenProfile, SourceRecord


class GoldenProfileBuilder:
    @staticmethod
    def _best(records: list[SourceRecord], attr: str, is_verified: Callable) -> str:
        """Verified first, then most recently loaded."""
        candidates = [r for r in records if getattr(r, attr)]
        candidates.sort(key=lambda r: (is_verified(r), r.loaded_at), reverse=True)
        return getattr(candidates[0], attr) if candidates else ""

    def build(self, golden_id: str, records: list[SourceRecord]) -> GoldenProfile:
        names = Counter(r.name_norm for r in records if r.name_norm)            # most frequent name
        cats = Counter(r.attrs["category"] for r in records if r.attrs.get("category"))
        bands = [r.attrs["age_band"] for r in records if r.attrs.get("age_band")]
        return GoldenProfile(
            golden_id=golden_id,
            mobile=self._best(records, "mobile_norm", lambda r: r.attrs.get("mobile_verified", False)),
            email=self._best(records, "email_norm", lambda r: r.email_verified),
            name=names.most_common(1)[0][0] if names else "",
            first_seen=min(r.loaded_at for r in records),
            last_seen=max(r.loaded_at for r in records),
            total_spend_12m=sum(r.attrs.get("spend", 0) for r in records),
            visits_12m=sum(r.attrs.get("visits", 0) for r in records),
            favourite_category=cats.most_common(1)[0][0] if cats else "",
            age_band=bands[0] if bands else "",
        )
