# RET-CP-04 Customer Segmentation & Profiling: Sprint 2 REST API

Flask + MySQL + SQLAlchemy + Flask-Migrate. It exposes the Sprint 1 logic (clean, match, profile,
consent, segment, export) as an API under `/api/v1`.

```
Postman / pytest -> api/routes -> api/services -> domain packages -> SQLAlchemy models -> MySQL
```

## Project structure
* `app/` contains the Flask application factory, configuration, extensions, persistence models, and CLI.
* `api/routes/` defines HTTP endpoints; `api/services/` coordinates request-level workflows.
* `consent/`, `golden/`, `ingest/`, `matching/`, and `segments/` contain feature-focused domain logic.
* `sql/`, `data/`, `postman/`, and `tests/` contain database scripts, sample data, API requests, and tests.

## 1. Setup
```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                      # then edit DATABASE_URL and SECRET_KEY
mysql -u root -p -e "CREATE DATABASE retail_cp04 CHARACTER SET utf8mb4"
```
MySQL 8.0.16 or newer is needed (older versions ignore CHECK constraints).
The development and production configurations require `DATABASE_URL`; the app fails at startup if it is missing. Tests use their own in-memory SQLite configuration.

## 2. Create the tables (pick ONE way per database)
**A. Flask-Migrate (recommended, W5D5):**
```bash
flask db init            # once; creates migrations/
flask db migrate -m "initial tables"
flask db upgrade
```
Adding a column later: edit `app/models.py`, then `flask db migrate -m "add column"` and `flask db upgrade`.

**B. Plain SQL (W4D4):** `mysql -u root -p < sql/schema.sql`

## 3. Run
```bash
flask run                       # http://localhost:5000/api/v1/health
flask seed-demo                 # optional: loads data/sample_data.json
pytest -v
```
Import `postman/RET-CP-04.postman_collection.json` into Postman (variable `baseUrl`).

## 4. Endpoints
| Method and URL | Success | Errors |
|---|---|---|
| `GET /api/v1/health` | 200 with status and database backend | 500 database unavailable |
| `POST /api/v1/ingest/{source}` (pos, ecommerce, loyalty) | 201 | 400 unknown source or bad body |
| `GET /api/v1/review-queue` | 200 | none |
| `POST /api/v1/review-queue/{id}/decision` `{"decision":"accept"\|"reject"}` | 200 | 404, 409 already decided, 422 bad decision |
| `POST /api/v1/golden/{golden_id}/unmerge` `{"source_system","source_id"}` | 200 | 404, 422 only link |
| `PUT /api/v1/consent/{golden_id}` `{"marketing_email": true}` | 200 | 404 unknown profile, 422 bad flags |
| `POST /api/v1/segments` `{"name","rules":[{"field","op","value"}]}` | 201 | 422 invalid rule, 409 duplicate name |
| `POST /api/v1/segments/{id}/export` `{"channel":"email"}` | 200 | 404, 422 nobody consented |

Extras for the demo: `GET /golden`, `GET /golden/{id}`, `GET /segments`, `POST /segments/{id}/refresh`.
Every error body is `{"error": "message"}`.

Rule fields: `total_spend_12m`, `visits_12m` (numbers), `favourite_category`, `age_band` (text, `=` or `!=`),
`consent.marketing_email` / `_sms` / `_whatsapp` / `analytics` (true or false).

## 5. Business rules
R-01 mobiles stored as E.164 | R-02 match on verified email or equal mobile, never name alone |
R-03 score >= 0.90 merges, 0.70 to 0.89 goes to review | R-04 latest consent wins, so a withdrawal removes the person at the next refresh/export |
R-05 only the age band is stored | R-06 exports hold golden_id and channel only | R-07 under-18 or unknown age is never marketed to

## 6. Acceptance tests
`tests/test_acceptance_t01_t08.py` holds T-01 to T-08 (mobile normalisation, deterministic link, name alone,
thresholds, unmerge, consent removal, export filter, under-18). `tests/test_api_errors.py` checks every status code.
`tests/test_unit_logic.py` tests the pure logic without a database. Tests use in-memory SQLite.

## 7. Assumptions to confirm against the TDD
* Probabilistic score formula: `0.5*name_sim + 0.3*same_postcode + 0.2*same_email_local_part` (see `app/services/matching.py`). Replace with TDD section 15.
* `review_item` is an extra (7th) table so review decisions have an id (404 / 409).
* `source_record` has extra columns (spend, visits, category, age_band, mobile_verified) needed to compute golden_profile.
* Success codes, request bodies and the 422 case for consent are inferred from the backlog. Check TDD section 14.
