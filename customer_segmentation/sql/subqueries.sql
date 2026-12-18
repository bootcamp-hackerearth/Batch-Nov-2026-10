-- Subqueries, correlated subqueries and CTEs (W5D3)
USE retail_cp04;
-- 1. Scalar subquery: customers who spent more than the average
SELECT golden_id, name, total_spend_12m FROM golden_profile
WHERE total_spend_12m > (SELECT AVG(total_spend_12m) FROM golden_profile);

-- 2. Correlated subquery: the LATEST consent row per customer and purpose (R-04: latest wins)
SELECT c.golden_id, c.purpose, c.granted FROM consent c
WHERE c.id = (SELECT MAX(c2.id) FROM consent c2 WHERE c2.golden_id = c.golden_id AND c2.purpose = c.purpose);

-- 3. EXISTS: adults whose latest email consent is "yes" (R-04 + R-07)
SELECT g.golden_id, g.name FROM golden_profile g
WHERE g.age_band IS NOT NULL AND g.age_band <> '<18'
  AND EXISTS (SELECT 1 FROM consent c
              WHERE c.golden_id = g.golden_id AND c.purpose = 'marketing_email' AND c.granted = 1
                AND c.id = (SELECT MAX(c2.id) FROM consent c2
                            WHERE c2.golden_id = c.golden_id AND c2.purpose = c.purpose));

-- 4. Profiles with no pending review involving any of their source records
SELECT g.golden_id FROM golden_profile g
WHERE NOT EXISTS (SELECT 1 FROM identity_link l JOIN review_item r
                    ON (r.a_system = l.source_system AND r.a_id = l.source_id)
                    OR (r.b_system = l.source_system AND r.b_id = l.source_id)
                  WHERE l.golden_id = g.golden_id AND r.status = 'pending');

-- 5. The same as query 3 written with WITH (CTE)
WITH latest AS (
  SELECT c.golden_id, c.purpose, c.granted FROM consent c
  WHERE c.id = (SELECT MAX(c2.id) FROM consent c2 WHERE c2.golden_id = c.golden_id AND c2.purpose = c.purpose)
)
SELECT g.golden_id, g.name FROM golden_profile g
JOIN latest ON latest.golden_id = g.golden_id AND latest.purpose = 'marketing_email' AND latest.granted = 1
WHERE g.age_band IS NOT NULL AND g.age_band <> '<18';
