from datetime import datetime
from decimal import Decimal
from uuid import uuid4
from models import SourceRecord, ReviewItem
from matching.probabilistic import find_probable_matches, decide_review, auto_close_stale
from golden.recalc import Sale
from golden.merge import merge_records
from golden.unmerge import unmerge_record

now = datetime(2026, 12, 2)

# ---- F-03 / T-04 ----
r1 = SourceRecord("pos", "P1", name_norm="ASHA NAIR", postcode="670101")
r2 = SourceRecord("ecom", "E1", name_norm="ASHA NAIRR", postcode="670101")
r3 = SourceRecord("pos", "P2", name_norm="RAVI KUMAR", postcode="670102")
r4 = SourceRecord("ecom", "E2", name_norm="RAVI KUMARR", postcode="670102")
r5 = SourceRecord("pos", "P3", name_norm="MEERA JOSE", postcode="670103")
r6 = SourceRecord("ecom", "E3", name_norm="MEERA JOSEE", postcode="670103")
addresses = {("pos", "P1"): "12 MG Road", ("ecom", "E1"): "12 mg road",
             ("pos", "P2"): "5 Beach Road", ("ecom", "E2"): "5 beach road",
             ("pos", "P3"): "7 Hill Street", ("ecom", "E3"): "99 Lake View"}
spends = {("pos", "P1"): {"Apparel": 500, "Grocery": 200},
          ("ecom", "E1"): {"Apparel": 450, "Grocery": 250}}

to_merge, to_review = find_probable_matches([r1, r2, r3, r4, r5, r6], now, addresses, spends)
print(len(to_merge), to_merge[0][2].score)                      # 1 0.988
print(len(to_review), to_review[0].record_a, to_review[0].score) # 1 ('pos', 'P2') 0.791

decide_review(to_review[0], "merge", "reviewer1", now)
print(to_review[0].status)                                       # merged
try:
    decide_review(to_review[0], "keep_separate", "reviewer2", now)
except ValueError as e:
    print("Correctly rejected:", e)

old = ReviewItem(uuid4(), ("pos", "P3"), ("ecom", "E3"), 0.75, datetime(2026, 10, 1))
fresh = ReviewItem(uuid4(), ("pos", "P4"), ("ecom", "E4"), 0.75, datetime(2026, 11, 20))
print(auto_close_stale([old, fresh], now), old.status, fresh.status)   # 1 auto_closed open

# ---- F-04 / T-05 ----
a = SourceRecord("pos", "P1", mobile_norm="+919876543210", email_norm="a@b.com",
                 email_verified=True, name_norm="ASHA NAIR", loaded_at=datetime(2025, 3, 1))
b = SourceRecord("ecom", "E1", mobile_norm="+919876543210", name_norm="ASHA NAIR",
                 loaded_at=datetime(2026, 6, 1))
c = SourceRecord("loyalty", "L1", mobile_norm="+919876543210", name_norm="ASHA NAYAR",
                 loaded_at=datetime(2026, 10, 1))
sales = [Sale("pos", "P1", "Apparel", Decimal("8000"), datetime(2026, 5, 1)),
         Sale("ecom", "E1", "Grocery", Decimal("1500"), datetime(2026, 9, 1)),
         Sale("loyalty", "L1", "Footwear", Decimal("700"), datetime(2026, 10, 5))]

merged = merge_records([a, b, c], "mobile", 1.0, sales, now)
print(len(merged.links), merged.audit.action)                    # 3 merge
print(merged.profile.total_spend_12m, merged.profile.favourite_category)   # 10200.00 Apparel

res = unmerge_record(merged.profile.golden_id, [a, b, c], merged.links,
                     "loyalty", "L1", sales, now, "user42")
print(res.original_profile.total_spend_12m, res.original_profile.name)     # 9500.00 ASHA NAIR
print(res.new_profile.total_spend_12m, res.new_profile.name, res.new_profile.favourite_category)
# 700.00 ASHA NAYAR Footwear
print(res.new_profile.golden_id != res.original_profile.golden_id)         # True
print(len(res.remaining_links), res.new_link.match_rule)                   # 2 manual
print(res.audit.action, res.audit.source_refs)
# unmerge [{'source_system': 'loyalty', 'source_id': 'L1'}]

try:
    unmerge_record(res.new_profile.golden_id, [c], [res.new_link], "loyalty", "L1", sales, now, "user42")
except ValueError as e:
    print("Correctly rejected:", e)                              # cannot unmerge the only link