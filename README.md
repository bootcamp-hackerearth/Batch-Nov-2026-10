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

W4D5
Created the merge_audit MySQL table/model, and built the POST /api/v1/ingest/{source} endpoint to load a batch of source records (returning 400 if the source is unknown).