USE customer_identity;

-- ---------- cleanup (DML: DELETE ... WHERE) ----------
DELETE FROM review_queue WHERE source_id_a LIKE 'SEED-%';
DELETE FROM merge_audit  WHERE golden_id LIKE 'aaaaaaaa-0000-0000-0000-00000000000_';
DELETE FROM consent      WHERE golden_id LIKE 'aaaaaaaa-0000-0000-0000-00000000000_';
DELETE FROM identity_link WHERE source_id LIKE 'SEED-%';
DELETE FROM golden_profile WHERE golden_id LIKE 'aaaaaaaa-0000-0000-0000-00000000000_';
DELETE FROM source_record WHERE source_id LIKE 'SEED-%';


-- 1) raw records (DML: INSERT) --
INSERT INTO source_record
    (source_system, source_id, mobile_norm, email_norm, email_verified, name_norm, postcode)
VALUES
    ('pos',     'SEED-P1', '+919876500001', 'ravi.seed@example.com',  1, 'RAVI KUMAR',  '628001'),
    ('ecom',    'SEED-E2', '+919876500002', NULL,                     0, 'RAVI KUMARR', '628001'),
    ('loyalty', 'SEED-L3', NULL,            NULL,                     0, 'PRIYA NAIR',  '600001'),
    ('pos',     'SEED-P4', '+919876500004', 'anita.seed@example.com', 1, 'ANITA JOSEPH','682001'),
    ('ecom',    'SEED-E5', NULL,            'anita.seed@example.com', 1, 'A JOSEPH',    '682001');

-- 2) golden profiles (4 real customers) --
INSERT INTO golden_profile
    (golden_id, mobile, email, name, first_seen, last_seen, total_spend_12m, visits_12m, favourite_category)
VALUES
    ('aaaaaaaa-0000-0000-0000-000000000001', '+919876500001', 'ravi.seed@example.com',  'RAVI KUMAR',  '2026-01-10', '2026-12-01', 15400.00, 9, 'Apparel'),
    ('aaaaaaaa-0000-0000-0000-000000000002', '+919876500002', NULL,                     'RAVI KUMARR', '2026-11-20', '2026-11-20',   900.00, 1, 'Grocery'),
    ('aaaaaaaa-0000-0000-0000-000000000003', NULL,            NULL,                     'PRIYA NAIR',  '2026-03-05', '2026-12-10',  4300.00, 4, 'Beauty'),
    ('aaaaaaaa-0000-0000-0000-000000000004', '+919876500004', 'anita.seed@example.com', 'ANITA JOSEPH','2026-02-14', '2026-12-05',  8200.00, 5, 'Grocery');

-- 3) links: which raw record belongs to which profile --
INSERT INTO identity_link (golden_id, source_system, source_id, match_rule, score)
VALUES
    ('aaaaaaaa-0000-0000-0000-000000000001', 'pos',     'SEED-P1', 'manual', 1.000),
    ('aaaaaaaa-0000-0000-0000-000000000002', 'ecom',    'SEED-E2', 'manual', 1.000),
    ('aaaaaaaa-0000-0000-0000-000000000003', 'loyalty', 'SEED-L3', 'manual', 1.000),
    ('aaaaaaaa-0000-0000-0000-000000000004', 'pos',     'SEED-P4', 'manual', 1.000),
    ('aaaaaaaa-0000-0000-0000-000000000004', 'ecom',    'SEED-E5', 'email',  1.000);

-- 4) audit row for Anita's earlier merge --
INSERT INTO merge_audit (id, action, golden_id, source_refs, performed_by)
VALUES ('cccccccc-0000-0000-0000-000000000001', 'merge', 'aaaaaaaa-0000-0000-0000-000000000004',
        '[{"source_system": "ecom", "source_id": "SEED-E5"}]', 'system');

-- 5) consent history --
INSERT INTO consent (golden_id, purpose, granted, source)
VALUES
    ('aaaaaaaa-0000-0000-0000-000000000001', 'marketing_email', 1, 'web'),
    ('aaaaaaaa-0000-0000-0000-000000000003', 'marketing_sms',   0, 'store');

-- 6) one borderline pair waiting in the tray --
-- Ravi (SEED-P1) vs "Ravi Kumarr" (SEED-E2): same postcode, nearly the same name
INSERT INTO review_queue
    (review_id, source_system_a, source_id_a, source_system_b, source_id_b, score, status)
VALUES
    ('bbbbbbbb-0000-0000-0000-000000000001', 'ecom', 'SEED-E2', 'pos', 'SEED-P1', 0.797, 'open');


-- ---------- quick check ----------
SELECT 'source_record' AS table_name, COUNT(*) AS seed_rows FROM source_record WHERE source_id LIKE 'SEED-%'
UNION ALL SELECT 'golden_profile', COUNT(*) FROM golden_profile WHERE golden_id LIKE 'aaaaaaaa-%'
UNION ALL SELECT 'identity_link',  COUNT(*) FROM identity_link  WHERE source_id LIKE 'SEED-%'
UNION ALL SELECT 'review_queue',   COUNT(*) FROM review_queue   WHERE source_id_a LIKE 'SEED-%';


-- notes: seed data = a small made-up dataset for practising queries and testing the API
-- Safe to re-run: it first deletes old seed rows