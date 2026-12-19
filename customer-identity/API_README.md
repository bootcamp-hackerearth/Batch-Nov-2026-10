# RET-CP-04 Customer Identity API (Sprint 2)

Flask + MySQL service for customer segmentation and profiling. It merges duplicate customer records from POS, e-commerce and loyalty into golden profiles, respects marketing consent, builds segments, and exports consent-checked lists.

- Requirements: `RET-CP-04` BRD and TDD (features F-01 to F-08, rules R-01 to R-07, tests T-01 to T-08).
- Sprint 1: the business logic as pure Python functions (the clock is always passed in).
- Sprint 2: this API. Routes are thin: they read the request, call a service that loads rows from MySQL, call the Sprint 1 function, save the result and return JSON.

## 1. Setup

Needs Python 3.11 and MySQL 8.0.16 or higher (older versions do not enforce CHECK constraints).

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create two empty databases in MySQL (the second one is only for the automated tests):

```sql
CREATE DATABASE retail_cp04 CHARACTER SET utf8mb4;
CREATE DATABASE retail_cp04_test CHARACTER SET utf8mb4;
```

Copy `.env.example` to `.env` and fill in the values. `.env` is never committed.

| Variable | Meaning |
|---|---|
| `DATABASE_URL` | Real database, for example `mysql+pymysql://user:password@localhost:3306/retail_cp04` |
| `TEST_DATABASE_URL` | Test database. Its name must end with `_test`; the tests wipe it |
| `SECRET_KEY` | Flask secret key. Generate one: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `EXPORT_DIR` | Optional. Where export CSV files are written (default: `exports/`) |

Create the tables with the migrations (see section 6), then start the server:

```powershell
flask --app api db upgrade
flask --app api run
```

Check it is up: http://127.0.0.1:5000/api/v1/health returns `{"status": "ok"}`.

## 2. Endpoints

Base URL `http://127.0.0.1:5000`. All bodies are JSON except ingest and sales (NDJSON). Endpoints 1 to 7 are the ones in TDD Section 14; endpoint 8 is an addition (see section 8). Errors always look like `{"error": "message"}`.

| # | Method and path | Purpose | Success | Errors |
|---|---|---|---|---|
| 1 | `POST /api/v1/ingest/{source}` | Load a batch of source records | 200 `{loaded, rejected, reasons}` | 400 unknown source |
| 2 | `GET /api/v1/review-queue` | Probable matches waiting for review | 200 `[ {item_id, pair, score, fields, created_at} ]` | none |
| 3 | `POST /api/v1/review-queue/{id}/decision` | Accept or reject a probable match | 200 `{status}` | 404, 409 already decided, 422 |
| 4 | `POST /api/v1/golden/{golden_id}/unmerge` | Split a source record off a golden profile | 200 `{new_golden_id}` | 404, 422 only link |
| 5 | `PUT /api/v1/consent/{golden_id}` | Change a consent flag | 200 `{consent}` | 404 unknown profile, 422 unknown purpose |
| 6 | `POST /api/v1/segments` | Create a segment | 201 `{segment_id, member_count, samples}` | 422 invalid rule |
| 7 | `POST /api/v1/segments/{id}/export` | Export membership to marketing | 202 `{export_id, count}` | 404, 422 consent filter removes everyone |
| 8 | `POST /api/v1/sales` | Load purchases (addition beyond the TDD) | 200 `{loaded, rejected, reasons, profiles_updated}` | none (bad rows are listed in `reasons`) |

An extra `GET /api/v1/health` only proves the app is running.

### 2.1 Ingest

`source` is `pos`, `ecom` or `loyalty`. The body has one JSON record per line (`Content-Type: application/x-ndjson`).

| Source | Fields |
|---|---|
| pos | `id`, `mobile`, `email`, `name`, `store`, `postcode`, `email_verified` |
| ecom | `account_id`, `phone`, `email`, `name`, `postcode`, `email_verified` |
| loyalty | `member_id`, `mobile`, `postcode` |

Any source may also send the optional `address_line` and `date_of_birth` (`YYYY-MM-DD`).

```json
{"id": "P-1001", "mobile": "098765 43210", "email": " Asha.Nair@Mail.com ", "name": "Asha  Nair", "postcode": "682001", "email_verified": true}
```

Response: `{"loaded": 1, "rejected": 0, "reasons": []}`. Each rejected record gives `{source_id, reason}`. Reasons include `invalid mobile`, `already loaded`, `invalid date_of_birth`, `... too long`, `matches more than one golden profile (manual merge needed)` and `line N: not valid JSON`.

What happens to each record:
1. Mobile is stored as E.164 (+91 default), email lower case, name upper case.
2. Verified email equal, or mobile equal, links it to that golden profile (`match_rule` email or mobile, score 1.0). Name alone never matches.
3. If there is no such match, it is scored against records with the same postcode: 0.90 or more merges, 0.70 to 0.89 goes to the review queue, below 0.70 does nothing.
4. If still nothing, it becomes a new golden profile.
5. Every merge writes a row to `merge_audit`.

### 2.2 Review queue

`GET` returns only open items. `fields` shows name, postcode and address of both records (never mobile or email).

`POST .../decision` body: `{"decision": "merge" | "keep_separate", "reviewer": "name"}`. Response `{"status": "merged"}` or `{"status": "kept_separate"}`. A merge joins the two golden profiles: the older one survives, links and consent history move to it, it is recalculated and an audit row is written. Check order: 404, then 422, then 409.

### 2.3 Unmerge

Body: `{"source_system": "ecom", "source_id": "E-501", "reason": "text"}`. The record gets a new golden profile (link `manual`, score 1.0). Both profiles are recalculated and an `unmerge` row is written to `merge_audit`. The `reason` is accepted but not stored (the TDD table has no column for it). The new profile starts with no consent.

### 2.4 Consent

Body: `{"purpose": "marketing_email", "granted": false, "source": "web"}`.

- purposes: `marketing_email`, `marketing_sms`, `marketing_whatsapp`, `analytics`
- sources: `store`, `web`, `app`, `call_centre`

Response: `{"consent": {"analytics": false, "marketing_email": false, "marketing_sms": true, "marketing_whatsapp": false}}`. Every change is a new history row. No consent record means no consent. Withdrawing any marketing purpose removes the customer from all segments immediately (R-04); the nightly refresh is the safety net.

### 2.5 Segments

Body: `{"name": "Big apparel spenders", "rule_json": {...}, "owner": "optional"}`.

Rule format (AND only): `{"all": [{"field": "total_spend_12m", "op": ">=", "value": 10000}, {"field": "favourite_category", "op": "=", "value": "Apparel"}, {"field": "consent.marketing_email", "op": "=", "value": true}]}`

Rejected with 422: unknown fields or operators, and sensitive attributes such as health, religion, precise location and date of birth (R-05). Customers under 18 are never members (R-07). Response `samples` has up to five masked names.

### 2.6 Export

Body: `{"channel": "email" | "sms" | "whatsapp"}`. Only members who currently have consent for that channel are exported. The file `exports/<export_id>.csv` has exactly two columns, `golden_id` and `channel` (R-06). 422 if nobody is left or the segment is empty.

### 2.7 Sales (addition beyond the TDD)

Body: NDJSON, one sale per line (`Content-Type: application/x-ndjson`):

```json
{"source_system": "pos", "source_id": "P-1001", "category": "Apparel", "amount": 4500, "sold_at": "2026-12-01T10:30:00"}
```

- `source_system` is `pos`, `ecom` or `loyalty`. `source_id` is the id of the source record the purchase belongs to.
- `amount` is a number of 0 or more (stored with 2 decimals). `sold_at` is an ISO date or date-time, not in the future.
- Sales can be loaded **before** their source record exists. This is what lets probabilistic matching see the spend pattern when the record arrives (spend per category is compared by cosine similarity, 20% of the score).
- Sales for records that are already linked recalculate their golden profiles (total spend and visits over the last 365 days, favourite category). `profiles_updated` says how many.
- An identical sale (same record, category, amount and time) is rejected as `duplicate sale`, so a file can be re-sent safely. Other reasons: `unknown source_system`, `invalid source_id`, `invalid category`, `invalid amount`, `invalid sold_at`, `sold_at is in the future`.
- Loading sales does not re-score pairs that were already ingested.

## 3. Database

Tables from TDD Section 13: `source_record`, `identity_link`, `golden_profile`, `consent`, `segment`, `merge_audit`. Added by this project (not in the TDD): `review_queue`, `sale`, `segment_member`. Added columns: `source_record.address_line`, `source_record.date_of_birth`, `consent.id`.

Type mapping from the TDD's PostgreSQL types: UUID to `CHAR(36)`, JSONB to `JSON`, TEXT to `VARCHAR(n)`, TIMESTAMP to `DATETIME`, NUMERIC to `DECIMAL`. All tables are InnoDB, utf8mb4, and use CHECK constraints for the rules in the TDD.

## 4. Nightly segment refresh (F-08, BR-03)

`refresh_segments.py` refreshes every segment that has not been refreshed since the last 03:00 IST, rebuilding its members and count. Run it by hand or schedule it with Windows Task Scheduler (daily at 03:00; program = the venv `python.exe`, arguments = `refresh_segments.py`, start in = the project folder).

## 5. Tests

```powershell
python -m pytest -q
```

All tests are API-level (`tests/test_api_*.py`) and run against `TEST_DATABASE_URL`. They are skipped if it is missing, and the run stops if it points at the real database.

## 6. Migrations (Flask-Migrate)

```powershell
flask --app api db upgrade      # create or update all tables from the migrations
flask --app api db downgrade base   # remove them again
```

After changing a model: `flask --app api db migrate -m "describe the change"`, read the generated file in `migrations/versions/`, then run `upgrade`. To test from an empty database, drop and recreate the database in MySQL first (dropping tables is not enough, the `alembic_version` table must go too).

## 7. Postman

Import `postman/RET-CP-04.postman_collection.json`. Each run creates its own data, so it can be repeated. Run it in stages:

1. Run folders 0, 1 and 2. Request 0.1 creates a new run id (shown in the `run` collection variable and the Postman console).
2. In MySQL, run `SELECT golden_id FROM identity_link WHERE source_system = 'pos' AND source_id = 'D<run id>-P1';` and paste the result into the collection variable `goldenId`.
3. Run folders 3, 4, 5, 6 and 7 (not folder 0, so the run id stays the same). Folder 7 shows sales loaded before the records and an automatic merge.

## 8. Design decisions and assumptions

Choices not fixed by the BRD/TDD, to be confirmed with the mentor:

1. Flask and MySQL are used (TDD lists FastAPI/Spring Boot and PostgreSQL; the backlog uses Flask and MySQL).
2. Loyalty mobile is read as a plain number; the TDD says "mobile hash".
3. There is no "mobile verified" flag, so the best mobile is the most recent one.
4. `address_line` and `date_of_birth` are optional fields on source records. Age comes from the most recently loaded linked record. Unknown age is not excluded from marketing.
5. A marketing consent withdrawal removes the customer from all segments, not only the channel withdrawn.
6. Consent is stored as one row per purpose per change; the latest row wins, ties go to the later row.
7. `review_queue` (probable matches), `sale` (purchases, no foreign key so sales can arrive before their record) and `segment_member` (segment members, cascade delete) are extra tables.
7a. `POST /api/v1/sales` is an extra endpoint, because the TDD gives no source for the sales that F-05 and F-03 need. The BRD says capabilities outside its scope need an approved change request, so this is listed for the mentor to confirm.
8. A record with no match gets a link with rule `manual`, score 1.0.
9. Re-sending the same record is rejected as `already loaded`. A record that would join two golden profiles by email or mobile is rejected for a manual merge.
10. The review queue `fields` and the response shape of ingest (`rejected` is a count) are interpretations of the TDD.
11. The unmerge `reason` is not stored. Unmerge and ingest merges are recorded with `performed_by` set to `api_user` and `system`; there is no login yet.
12. The new profile created by an unmerge has no consent.
13. When two profiles merge, their consent histories are combined.
14. Export is a CSV file in `exports/`, not a call to a real marketing platform.
15. Segment membership is a snapshot taken when it is created or refreshed. A segment without a consent condition in its rule can add a customer back at refresh, but export still filters by channel consent.
16. Rule weights (0.5, 0.3, 0.2) and the 03:00 refresh time are constants in code.

## 9. Known limitations

- A shared family mobile can merge two different people (R-02 allows an equal mobile alone).
- After an unmerge, a later ingest could link the same record again. There is no "do not re-merge" memory.
- The 30-day auto-close of review items exists in Sprint 1 but is not scheduled.
- Golden profile spend, visits and favourite category are recalculated on merge, unmerge and when sales are loaded for a linked record. Pairs already ingested are not re-scored when sales arrive later.
- Postcode matching and segment building load data in memory; this will not scale to the 10 million customer target without changes.
- There is no authentication or role-based access yet.

## 10. Traceability

| Requirement | Description | Tests | Status |
|---|---|---|---|
| BR-01 | Customer profiles must merge duplicates using defined identity rules | T-01, T-02, T-03, T-04, T-05 (`test_api_T01_T02.py`, `test_api_T03_T04.py`, `test_api_T05_T06.py`) | Passed |
| BR-02 | Marketing use of customer data must respect recorded consent | T-06, T-07, T-08, R-05 (`test_api_T05_T06.py`, `test_api_T07_T08.py`) | Passed |
| BR-03 | Segment membership must be refreshed on a defined schedule | `test_api_refresh.py` and `refresh_segments.py` | Passed |

`tests/test_api_sales.py` covers the sales endpoint.

## 11. Open questions for the mentor

1. Loyalty mobile hash format, and mobile verification for F-05.
2. Do source records include an address line, and where do sales or transactions come from?
3. Where do date of birth and the age band live?
4. Should the unmerge `reason` be stored (a new column on `merge_audit`)?
5. Should consent removal be per channel or from all segments?
6. Should a no-match record carry `manual`, and what should happen when a record matches two profiles?
7. What should the review queue `fields` contain, and how is a reviewer identified?
8. Should the unmerged profile inherit consent, and should consent histories combine on a merge?
9. Is the CSV export enough, or should it call a marketing system? Is a scheduled script acceptable for the nightly refresh?
10. Is the extra `POST /api/v1/sales` endpoint acceptable as a change to the TDD scope, and where do real sales come from?