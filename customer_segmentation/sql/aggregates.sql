-- Aggregates and grouping (W5D1)
USE retail_cp04;
-- 1. Customers per favourite category
SELECT favourite_category, COUNT(*) AS customers FROM golden_profile GROUP BY favourite_category;
-- 2. Total and average spend per category
SELECT favourite_category, SUM(total_spend_12m) AS total_spend, ROUND(AVG(total_spend_12m),2) AS avg_spend
FROM golden_profile GROUP BY favourite_category;
-- 3. Categories with more than 1 customer (HAVING)
SELECT favourite_category, COUNT(*) AS customers FROM golden_profile
GROUP BY favourite_category HAVING COUNT(*) > 1;
-- 4. Source records per system
SELECT source_system, COUNT(*) AS records FROM source_record GROUP BY source_system;
-- 5. Profiles per age band
SELECT age_band, COUNT(*) AS profiles FROM golden_profile GROUP BY age_band;
-- 6. Review queue size by status
SELECT status, COUNT(*) AS items FROM review_item GROUP BY status;
-- 7. Consent rows per purpose
SELECT purpose, SUM(granted) AS granted_rows, COUNT(*) AS total_rows FROM consent GROUP BY purpose;
-- 8. Number of source records behind each golden profile
SELECT golden_id, COUNT(*) AS sources FROM identity_link GROUP BY golden_id ORDER BY sources DESC;
-- 9. Classify customers by spend (CASE)
SELECT golden_id, total_spend_12m,
  CASE WHEN total_spend_12m >= 10000 THEN 'high' WHEN total_spend_12m >= 5000 THEN 'medium' ELSE 'low' END AS spend_tier
FROM golden_profile;
-- 10. Merge / unmerge activity
SELECT action, COUNT(*) AS times FROM merge_audit GROUP BY action;
