from typing import Dict, List, Optional, Tuple

from models import SourceRecord


def deterministic_rule(a: SourceRecord, b: SourceRecord) -> Optional[str]:
    # F-02 / R-02: compare two records.
    # Returns "email", "mobile", or None. Never matches on name alone."""
    if (a.email_verified and b.email_verified
            and a.email_norm is not None and a.email_norm == b.email_norm):
        return "email"
    if a.mobile_norm is not None and a.mobile_norm == b.mobile_norm:
        return "mobile"
    return None


# def find_links(records: List[SourceRecord]) -> List[Tuple[SourceRecord, SourceRecord, str]]:
#     # Find deterministic links across many records without comparing every pair.
#     # Each record is linked to the first record that has the same verified email
#     # or the same mobile. Returns (first_record, this_record, match_rule).
#     first_by_email: Dict[str, SourceRecord] = {}
#     first_by_mobile: Dict[str, SourceRecord] = {}
#     links: Dict[tuple, Tuple[SourceRecord, SourceRecord, str]] = {}

#     for r in records:
#         if r.email_verified and r.email_norm:
#             if r.email_norm in first_by_email:
#                 other = first_by_email[r.email_norm]
#                 links.setdefault((other.key, r.key), (other, r, "email"))
#             else:
#                 first_by_email[r.email_norm] = r

#         if r.mobile_norm:
#             if r.mobile_norm in first_by_mobile:
#                 other = first_by_mobile[r.mobile_norm]
#                 links.setdefault((other.key, r.key), (other, r, "mobile"))
#             else:
#                 first_by_mobile[r.mobile_norm] = r

#     return list(links.values())


# def group_records(records: List[SourceRecord]) -> List[List[SourceRecord]]:
#     # Group records that belong to the same person (one group = one golden profile).
    
#     parent = {r.key: r.key for r in records}

#     def find(key):
#         while parent[key] != key:
#             parent[key] = parent[parent[key]]
#             key = parent[key]
#         return key

#     for a, b, _rule in find_links(records):
#         root_a, root_b = find(a.key), find(b.key)
#         if root_a != root_b:
#             parent[root_b] = root_a

#     groups: Dict[tuple, List[SourceRecord]] = {}
#     for r in records:
#         groups.setdefault(find(r.key), []).append(r)
#     return list(groups.values())