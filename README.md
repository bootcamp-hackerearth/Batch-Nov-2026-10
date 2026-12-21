# Customer Segmentation & Profiling

A Flask REST API that builds a single customer view from POS, e-commerce and loyalty data, tracks marketing consent, lets marketers define segments, and exports only the customers who may be contacted.

Capstone project: UST Retail, RET-CP-04 (Customer Segmentation & Profiling).

## What it does

1. **Ingests** customer records from three sources (POS, e-commerce, loyalty) as NDJSON.
2. **Resolves identity**: links records of the same person into one *golden profile*.
   - Deterministic match: same mobile, or same verified email.
   - Probabilistic match: similar name plus shared postcode, email or mobile, scored 0 to 1.
   - Probable matches go to a **review queue** for a person to decide.
3. **Unmerges** a record from a golden profile if it was linked wrongly, with an audit row.
4. **Records consent** per purpose (email, SMS, WhatsApp, analytics) as a history, so the latest entry wins.
5. **Builds segments** from rules (AND / OR, nested) on an allow-list of fields, with a preview.
6. **Exports** a segment to CSV for a channel, keeping only customers aged 18 or over with current consent. The file contains `golden_id` and `channel` only.

## Tech stack

- Python 3, Flask, Flask-SQLAlchemy, Flask-Migrate (Alembic)
- MySQL through PyMySQL
- pytest

## Project structure

```
app/
  __init__.py            app factory, blueprint registered at /api/v1
  database.py            db and migrate objects
  api/
    ingest.py            POST /ingest/{source}
    review_queue.py      GET /review-queue, POST /review-queue/{id}/decision
    customer.py          POST /golden/{id}/unmerge, PUT /consent/{id}
    segments.py          POST /segments, POST /segments/{id}/export
  models/                SourceRecord, GoldenProfile, IdentityLink, Consent,
                         ReviewQueue, MergeAudit, Segment, SegmentExport
  services/
    matching.py          deterministic and probabilistic matching
    segment_service.py   rule validation and evaluation
  tests/                 pytest suite
migrations/              Alembic migrations
config.py                reads SECRET_KEY and DATABASE_URL from the environment
run.py                   entry point
exports/                 generated CSV files (git-ignored)
```

## Setup

### 1. Install

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Create the database

```sql
CREATE DATABASE customer_segmentation CHARACTER SET utf8mb4;
```

### 3. Configure

Create a `.env` file in the project root:

```
SECRET_KEY=change-me
DATABASE_URL=mysql+pymysql://<user>:<password>@localhost:3306/customer_segmentation
```

Never commit `.env`. It is already listed in `.gitignore`.

### 4. Create the tables

```bash
flask --app run db upgrade
```

### 5. Run

```bash
python run.py
```

The API is available at `http://127.0.0.1:5000/api/v1`.

## API

All paths are under `/api/v1`. There is no authentication.

| Method | Path | Purpose |
|---|---|---|
| POST | `/ingest/{source}` | Load records. `source` is `pos`, `ecommerce` or `loyalty` |
| GET | `/review-queue` | List open probable matches |
| POST | `/review-queue/{id}/decision` | `merge` or `keep_separate` |
| POST | `/golden/{golden_id}/unmerge` | Split a source record off a golden profile |
| PUT | `/consent/{golden_id}` | Grant or withdraw consent for a purpose |
| POST | `/segments` | Create a segment, returns count and up to 5 samples |
| POST | `/segments/{id}/export` | Export consented members of a segment to CSV |

### Examples

**Ingest** (body is NDJSON, one record per line):

```
POST /ingest/pos
{"source_id": "POS001", "name": "Ashwin Kumar", "mobile": "9876543210", "email": "ashwin@example.com", "email_verified": true, "postcode": "641001", "age": 25}
```

E-commerce records use `account_id` and loyalty records use `member_id` instead of `source_id`.
Response: `{loaded, rejected, created_profiles, linked_profiles, review_required, already_linked, reasons[]}`.

**Review decision:**

```
POST /review-queue/{id}/decision
{"decision": "merge", "reviewer": "analyst.name"}
```

`merge` links the new record to the existing record's golden profile, recalculates the profile and writes a `merge` row to `merge_audit`. `keep_separate` gives the new record its own golden profile.

**Unmerge:**

```
POST /golden/{golden_id}/unmerge
{"source_system": "ecommerce", "source_id": "ECOM101", "reason": "Different customers"}
```

**Consent:**

```
PUT /consent/{golden_id}
{"purpose": "marketing_email", "granted": false, "source": "web"}
```

Purposes: `marketing_email`, `marketing_sms`, `marketing_whatsapp`, `analytics`. Sources: `store`, `web`, `app`, `call_centre`.

**Segment:**

```
POST /segments
{
  "name": "High value apparel",
  "owner": "campaign.manager",
  "rule_json": {
    "logic": "AND",
    "conditions": [
      {"field": "total_spend_12m", "operator": "greater_than", "value": 10000},
      {"field": "favourite_category", "operator": "equals", "value": "Apparel"}
    ]
  }
}
```

Allowed fields: `total_spend_12m`, `visits_12m`, `favourite_category`, `name`.
Allowed operators: `equals`, `greater_than`, `less_than`, `contains`.
Any other field (for example religion or age) is rejected with 422.

**Export:**

```
POST /segments/{segment_id}/export
{"channel": "email"}
```

Returns `202` with `{export_id, count}` and writes `exports/<export_id>.csv`. Returns `422` if nobody is eligible.

## How matching works

Mobiles are normalised first (`+91 98765 43210` and `9876543210` are the same number).

**Deterministic** (score 1.0, auto-link): equal normalised mobile, or equal email with `email_verified = true` on both records. Name alone never links records.

**Probabilistic**: the pair must share a mobile, email or postcode, and the name similarity must be at least 0.85. Then:

```
score = 0.5 × name_similarity + 0.3 × postcode_match + 0.2 × spend_closeness
```

| Score | Outcome |
|---|---|
| 0.90 or more | auto-link |
| 0.70 to 0.89 | review queue |
| below 0.70 | new customer |

## Export rules

A customer is exported only if all three are true:

1. They match the segment rule when the export runs.
2. Their `age` is present and 18 or over.
3. Their latest consent entry for the channel is `granted = true`.

Withdrawing consent therefore takes effect on the next export.

## Tests

```bash
pytest
```

Tests use an in-memory SQLite database and do not touch your MySQL data.
