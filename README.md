# Batch-Nov-2026-10

# Customer segmentation & profiling (RET-CP-04)

# Problem Statement

Currently, customer segments are defined and maintained manually using spreadsheets and are updated only when major marketing campaigns are conducted.

Customer information is duplicated across different systems, resulting in multiple records for the same customer with conflicting details.

Additionally, marketing consent information is not consistently applied across systems.

As a result:
- Marketing teams target broad customer groups instead of specific audiences.
- Duplicate customer records lead to inaccurate customer information.
- Customer segmentation becomes difficult to maintain and reuse.
- Marketing campaigns may target customers who have withdrawn their consent.
- Marketing expenses are wasted due to irrelevant campaign targeting.
The business needs a centralized Customer Segmentation & Profiling System that can identify duplicate customer records, create unified customer profiles, manage customer consent, and automatically generate and update customer segments for targeted marketing campaigns.



W1D1
Created my pod's main Git repository, set up the folder structure (from TDD section 20), and add a README with the problem statement.

W1D3
Created a config.py file containing project threshold and default settings (from TDD section 19), keeping any secrets in a .env file.

W1D4
Wrote Python classes to model the source_record and identity_link database tables with their required fields.

W1D5
Wrote Python classes to model the GoldenProfile and Consent database tables with their required fields.

W2D1
Wrote a Python class to model the segment table with its required fields.

W2D2
Wrote a Python class to model MergeAudit model and match scoring function

W2D3
Implemented the Golden Profile Recalculation (F-05) algorithm as a pure function, and built F-01 to load customer records from three sources (point-of-sale, e-commerce, and loyalty).
Check: Loyality mobile number is taken as plain number but in BRD it is given as mobile hash

W2D4
Implemented F-02 (Deterministic Matching) to match customer records when verified emails or normalized mobile numbers are identical.

W2D5
Implemented F-03 (Probabilistic Matching) using Jaro-Winkler name similarity (≥ 0.85) + matching postcode, and build F-04 (Merge and Unmerge) to combine records into one golden profile.

W3D1
Implemented F-05 (Golden Profile) to pick the best verified mobile/email/name and dates, and F-06 (Consent) to track marketing/analytics consent flags per customer.

W3D2
Implemented F-07 (Segment Builder) to filter golden profiles based on rules (e.g., spend >= 10,000, category = 'Apparel', and email consent = true).

W3D3
Implemented F-08 (Segment Refresh & Export) scheduled at 03:00 IST, and enforce rules R-01 (E.164 phone format), R-02 (no name-only matching), and R-03 (auto-merge at ≥ 0.90 score; review between 0.70–0.89).

W3D4
Enforced compliance rules R-04 (remove withdrawn consent within 24h), R-05 (block sensitive attributes), R-06 (export only golden_id and channel), and R-07 (exclude customers under 18 from marketing).

W3D5
Wrote pytest unit tests for every function you built in Sprint 1 and  all tests passed.


# SPRINT 2

W4D1
Created the source_record MySQL table (with keys and constraints) and its SQLAlchemy model.

W4D2
Created the identity_link and golden_profile MySQL tables and their SQLAlchemy models.

W4D3
Created the consent and segment MySQL tables and their SQLAlchemy models.

W4D4
Created the merge_audit MySQL table/model, and built the POST /api/v1/ingest/{source} endpoint to load a batch of source records (returning 400 if the source is unknown).

W4D5
W4D5: Review queue and probabilistic matching (Week 4 checkpoint)

**Completed**
- Added the `review_queue` table and model. Each row holds a probable match: a pair of source records, a score, and a status (open, merged, kept_separate, auto_closed).
- Connected probabilistic matching (F-03, R-03) to ingest. It runs only when no verified-email or mobile match is found. The new record is scored against records in the same postcode:
  - 0.90 or more: merged automatically
  - 0.70 to 0.89: added to the review queue
  - below 0.70: no action
- Added `GET /api/v1/review-queue`, which lists the open items.
- Added `POST /api/v1/review-queue/{id}/decision` with `{decision: merge | keep_separate, reviewer}`. It returns 404 for an unknown item, 409 if already decided, and 422 for an invalid decision or a missing reviewer.
- A "merge" decision joins the two golden profiles. The older profile survives, links and consent history move to it, the profile is recalculated, and a row is written to `merge_audit`.
- Removed the foreign key from `sale`, so sales can be loaded before their source record. Without this, a new record's spend pattern was always empty and its score could never reach 0.90.

**Design decisions**
- The `review_queue` table is not in the TDD. It stores the Sprint 1 `ReviewItem`, and a unique pair constraint prevents queueing the same two records twice.
- The review queue response shows name, postcode and address only. It never shows mobile or email (data minimisation).
- Business logic stays in the Sprint 1 functions. The routes are thin and the services in `api/services/` connect them to MySQL.

**Pending / known limitations**
- The 30-day auto-close of old review items exists in Sprint 1 but is not scheduled yet.
- Golden profile spend, visits and favourite category are recalculated only on merge or unmerge. A sales loader that also recalculates is still to come.
- Postcode matching scans every record in the postcode, which would not scale to 10 million customers.
- There is no memory of "do not re-merge" after an unmerge.

**Open questions for the mentor**
- What should the review queue's `fields` contain?
- How is a reviewer identified: a login, or a name string?
- Should consent histories be combined when two profiles merge?


W5D1
Built POST /api/v1/golden/{golden_id}/unmerge (split a record from a golden profile; 404 / 422 errors) and PUT /api/v1/consent/{golden_id} (update customer consent flags; 404 / 422 errors).


W5D2: Segments and export

- Added `POST /api/v1/segments` (201, 422 for an invalid or sensitive rule) and `POST /api/v1/segments/{id}/export` (202, 422 if the consent filter removes everyone). Membership is stored in a new `segment_member` table, and exports are CSV files with `golden_id` and `channel` only.
- Source records accept an optional `date_of_birth` (R-07), and withdrawing marketing consent now removes the customer from all segments.
- Pending: the nightly 03:00 refresh job (F-08) is not built yet, so segment membership is a snapshot until then.


W5D3
Wrote automated acceptance tests (in pytest) for T-01 (mobile normalization), T-02 (deterministic linking), T-03 (no matching on name alone), and T-04 (probabilistic score thresholds).

W5D4
Wrote automated acceptance tests (in pytest or Postman) for T-05 (unmerge), T-06 (consent removal), T-07 (export filter), and T-08 (under-18 exclusion).

W5D5
Added Flask-Migrate migrations for all tables (verified from an empty database, both upgrade and downgrade), moved SECRET_KEY to .env, exported the Postman collection and wrote the API README (API_README.md).

Additions after W5D5
- Added refresh_segments.py, the nightly 03:00 IST segment refresh (F-08, BR-03).
- Added POST /api/v1/sales, which loads purchases and recalculates the golden profiles of linked records.
- Removed unused Sprint 1 functions, the Sprint 1 unit tests and the demo script; every rule is now tested through the API.


W6D1
Built the base layout (header, nav, main, footer) for your Customer Segmentation & Profiling app using Bootstrap 5 and CSS variables.

W6D2
Added action buttons for POST /api/v1/ingest/{source} with a confirmation step and status message.

W6D3
Built the review-queue list page using a Bootstrap table that loads data with fetch() from GET /api/v1/review-queue.

W6D4
Added action buttons for POST /api/v1/review-queue/{id}/decision with confirmation and a status message.

W6D5
Reviewed pages across phone, tablet, and desktop widths and fix any layout or contrast issues.

W7D1
Added action buttons for POST /api/v1/golden/{golden_id}/unmerge with confirmation and a status message.

W7D2
Built the segments form page with HTML5 validation that submits via fetch() to POST /api/v1/segments.

W7D3
Added action buttons for POST /api/v1/segments/{id}/export with confirmation and a status message.

W7D4
Built a dashboard with Bootstrap cards displaying key counts and status from source_record, identity_link, golden_profile, and consent.