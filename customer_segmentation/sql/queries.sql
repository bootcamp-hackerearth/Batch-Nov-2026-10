-- 10 documented SELECT queries (W4D5)
USE retail_cp04;
-- 1. All golden profiles, biggest spenders first
SELECT golden_id, name, total_spend_12m FROM golden_profile ORDER BY total_spend_12m DESC;
-- 2. Customers who love Apparel
SELECT golden_id, name FROM golden_profile WHERE favourite_category = 'Apparel';
-- 3. Source records loaded today
SELECT source_system, source_id, name_norm FROM source_record WHERE DATE(loaded_at) = CURDATE();
-- 4. Records with a mobile number in E.164 (R-01)
SELECT source_id, mobile_norm FROM source_record WHERE mobile_norm REGEXP '^\\+[0-9]{8,15}$';
-- 5. Adult customers only (R-07)
SELECT golden_id, age_band FROM golden_profile WHERE age_band IS NOT NULL AND age_band <> '<18';
-- 6. Pending review items, best score first
SELECT id, a_system, a_id, b_system, b_id, score FROM review_item WHERE status = 'pending' ORDER BY score DESC;
-- 7. Full consent history of one customer
SELECT purpose, granted, changed_at FROM consent WHERE golden_id = 'G-0001' ORDER BY id;
-- 8. Audit trail, newest first
SELECT id, action, golden_id, performed_at FROM merge_audit ORDER BY id DESC;
-- 9. Verified emails only
SELECT source_system, source_id, email_norm FROM source_record WHERE email_verified = 1;
-- 10. Segments and their sizes
SELECT segment_id, name, member_count, last_refreshed FROM segment ORDER BY member_count DESC;
