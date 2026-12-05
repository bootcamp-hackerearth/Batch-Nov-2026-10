import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Dict, List, Tuple

CATEGORIES = ["Apparel", "Grocery", "Footwear", "Electronics", "Home"]
FIRST_NAMES = ["ASHA", "RAVI", "MEERA", "ANU", "JOHN", "PRIYA", "KIRAN", "SANDHYA",
               "VIKRAM", "NEHA", "ROHAN", "ISHA", "SURESH", "LAKSHMI", "MANOJ",
               "FATIMA", "JOSEPH", "TARA", "GOPAL", "HARI", "DEEPA", "ABDUL",
               "NIKHIL", "BINDU", "SAJAN", "REMYA", "THOMAS", "ANITA", "FAROOK",
               "PAVITHRA"]
LAST_NAMES = ["NAIR", "KUMAR", "JOSE", "MENON", "PILLAI", "SHETTY", "VARMA", "IYER",
              "GEORGE", "MATHEW", "SHARMA", "KHAN", "REDDY", "BHAT", "DAS", "RAO",
              "PAUL", "SINGH", "NAMBIAR", "WARRIER", "KURUP", "PANICKER", "ISSAC",
              "CHERIAN", "DSOUZA", "FERNANDES", "PATEL", "MUKHERJEE", "GUPTA", "JOSHY"]
POSTCODES = ["670101", "670102", "670103", "670104", "670105", "670106"]
STREETS = ["MG Road", "Beach Road", "Hill Street", "Lake View", "Temple Road", "Market Lane"]


@dataclass
class Dataset:
    rows: Dict[str, List[dict]]             # raw rows per source
    labels: Dict[Tuple[str, str], int]      # (source, id) -> real customer number
    addresses: Dict[Tuple[str, str], str]   # (source, id) -> address line
    sales: List[dict]                       # raw sales per record
    consent_email: Dict[int, bool]          # customer -> marketing_email granted?
    birth_dates: Dict[int, date]            # customer -> date of birth
    kinds: Dict[int, str]                   # customer -> what kind of story it is
    now: datetime


def generate(seed: int = 42, now: datetime = datetime(2026, 12, 2, 10, 0)) -> Dataset:
    rng = random.Random(seed)
    firsts, lasts = FIRST_NAMES[:], LAST_NAMES[:]
    rng.shuffle(firsts)
    rng.shuffle(lasts)

    ds = Dataset(rows={"pos": [], "ecom": [], "loyalty": []}, labels={}, addresses={},
                 sales=[], consent_email={}, birth_dates={}, kinds={}, now=now)
    counters = {"pos": 0, "ecom": 0, "loyalty": 0}
    prefixes = {"pos": "P", "ecom": "E", "loyalty": "L"}
    used_mobiles = set()

    def new_mobile() -> str:
        while True:
            digits = str(rng.randint(9000000000, 9999999999))
            if digits not in used_mobiles:
                used_mobiles.add(digits)
                return digits

    def fmt_mobile(digits: str, style: int) -> str:
        if style == 1:
            return "0" + digits[:5] + " " + digits[5:]          # 098765 43210
        if style == 2:
            return "+91 " + digits[:5] + " " + digits[5:]       # +91 98765 43210
        return digits

    def name_of(i): return f"{firsts[i - 1]} {lasts[i - 1]}"
    def email_of(i): return f"{firsts[i - 1].lower()}.{lasts[i - 1].lower()}{i}@mail.com"
    def postcode_of(i): return POSTCODES[i % len(POSTCODES)]
    def address_of(i): return f"{10 + i} {STREETS[i % len(STREETS)]}"
    def category_of(i): return CATEGORIES[i % len(CATEGORIES)]

    def add(source, customer, name, mobile_raw, email, verified, postcode, address, category):
        counters[source] += 1
        sid = f"{prefixes[source]}-{counters[source]:04d}"
        if source == "pos":
            row = {"id": sid, "mobile": mobile_raw, "email": email, "name": name,
                   "store": "Kannur", "postcode": postcode, "email_verified": verified}
        elif source == "ecom":
            row = {"account_id": sid, "phone": mobile_raw, "email": email, "name": name,
                   "postcode": postcode, "email_verified": verified}
        else:
            row = {"member_id": sid, "mobile": mobile_raw, "postcode": postcode}
        ds.rows[source].append(row)
        key = (source, sid)
        ds.labels[key] = customer
        ds.addresses[key] = address
        for _ in range(2):
            ds.sales.append({"source_system": source, "source_id": sid,
                             "category": category, "amount": rng.randint(3000, 6000),
                             "sold_at": now - timedelta(days=rng.randint(10, 300))})

    # Customers 1-12: same verified email, different phones (POS + e-commerce)
    for i in range(1, 13):
        name2 = name_of(i) if i % 3 else f"{firsts[i - 1][0]} {lasts[i - 1]}"
        add("pos", i, name_of(i).title() + ".", fmt_mobile(new_mobile(), 1),
            f"  {email_of(i).title()} ", True, postcode_of(i), address_of(i), category_of(i))
        add("ecom", i, "  " + name2.lower().replace(" ", "  "), fmt_mobile(new_mobile(), 2),
            email_of(i), True, postcode_of(i), address_of(i), category_of(i))
        ds.kinds[i] = "same verified email"

    # Customers 13-18: same mobile (e-commerce + loyalty)
    for i in range(13, 19):
        digits = new_mobile()
        add("ecom", i, name_of(i), fmt_mobile(digits, 2), email_of(i), False,
            postcode_of(i), address_of(i), category_of(i))
        add("loyalty", i, None, fmt_mobile(digits, 1), None, False,
            postcode_of(i), address_of(i), category_of(i))
        ds.kinds[i] = "same mobile"

    # Customers 19-21: probable matches (typo in name, same postcode and address)
    for i in range(19, 22):
        typo = name_of(i) + name_of(i)[-1]
        category2 = category_of(i) if i < 21 else category_of(i + 1)   # 21: different spend
        add("pos", i, name_of(i), fmt_mobile(new_mobile(), 1), email_of(i), True,
            postcode_of(i), address_of(i), category_of(i))
        add("ecom", i, typo, fmt_mobile(new_mobile(), 2), "alt." + email_of(i), True,
            postcode_of(i), address_of(i), category2)
        ds.kinds[i] = "probable match" if i < 21 else "weak probable match (review)"

    # Customers 22-25: same name but different people (must NOT merge, T-03)
    for first, second in ((22, 23), (24, 25)):
        shared = name_of(first)
        add("pos", first, shared, fmt_mobile(new_mobile(), 1), email_of(first), True,
            postcode_of(first), address_of(first), category_of(first))
        add("ecom", second, shared, fmt_mobile(new_mobile(), 2), email_of(second), True,
            postcode_of(first), address_of(second), category_of(second))
        ds.kinds[first] = ds.kinds[second] = "same name, different people"

    # Customers 26-27: single records
    for i in (26, 27):
        add("pos", i, name_of(i), fmt_mobile(new_mobile(), 0), email_of(i), True,
            postcode_of(i), address_of(i), category_of(i))
        ds.kinds[i] = "single record"

    # Customers 28-29: bad phone numbers (rejected by R-01)
    for i, bad_mobile in ((28, "12345"), (29, "98765")):
        add("pos", i, name_of(i), bad_mobile, email_of(i), True,
            postcode_of(i), address_of(i), category_of(i))
        ds.kinds[i] = "invalid mobile"

    # Consent and dates of birth
    for i in range(1, 30):
        ds.consent_email[i] = (i % 4 != 0)
        ds.birth_dates[i] = date(1985 + i % 15, 1 + i % 12, 10)
    ds.birth_dates[10] = date(2012, 5, 1)      # under 18
    ds.birth_dates[27] = date(2011, 3, 9)      # under 18
    return ds