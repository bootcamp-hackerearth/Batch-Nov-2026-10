-- JOINs (W5D2)
USE retail_cp04;
-- 1. Every golden profile with its source records (INNER JOIN)
SELECT g.golden_id, g.name, l.source_system, l.source_id, l.match_rule, l.score
FROM golden_profile g JOIN identity_link l ON l.golden_id = g.golden_id ORDER BY g.golden_id;
-- 2. Profiles that have never given or withdrawn any consent (LEFT JOIN ... IS NULL)
SELECT g.golden_id, g.name FROM golden_profile g
LEFT JOIN consent c ON c.golden_id = g.golden_id WHERE c.id IS NULL;
-- 3. Profiles with a single source record (cannot be unmerged)
SELECT g.golden_id, g.name FROM golden_profile g
JOIN identity_link l ON l.golden_id = g.golden_id GROUP BY g.golden_id, g.name HAVING COUNT(*) = 1;
-- 4. Source records that share a postcode (self join)
SELECT a.source_system AS a_system, a.source_id AS a_id, b.source_system AS b_system, b.source_id AS b_id, a.postcode
FROM source_record a JOIN source_record b
  ON a.postcode = b.postcode AND (a.source_system, a.source_id) < (b.source_system, b.source_id);
-- 5. Review queue with both customers' names
SELECT r.id, r.score, sa.name_norm AS name_a, sb.name_norm AS name_b
FROM review_item r
JOIN source_record sa ON sa.source_system = r.a_system AND sa.source_id = r.a_id
JOIN source_record sb ON sb.source_system = r.b_system AND sb.source_id = r.b_id
WHERE r.status = 'pending';
-- 6. Four-table report: profile + links + source records + consent
SELECT g.golden_id, g.name, s.source_system, s.source_id, s.postcode, c.purpose, c.granted
FROM golden_profile g
JOIN identity_link l ON l.golden_id = g.golden_id
JOIN source_record s ON s.source_system = l.source_system AND s.source_id = l.source_id
LEFT JOIN consent c ON c.golden_id = g.golden_id
ORDER BY g.golden_id, s.source_system;
