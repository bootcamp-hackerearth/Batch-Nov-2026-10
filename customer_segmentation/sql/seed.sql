-- Demo data matching data/sample_data.json (W4D5). Run after schema.sql.
USE retail_cp04;
INSERT INTO source_record
 (source_system, source_id, mobile_norm, email_norm, email_verified, name_norm, postcode, spend, visits, category, age_band, loaded_at) VALUES
 ('pos','P1','+919876543210','priya.s@gmail.com',0,'priya sharma','641001',5200,6,'Apparel','25-34',NOW()),
 ('pos','P2','+919000011111','rahul@mail.com',0,'rahul kumar','600001',12000,8,'Electronics','35-44',NOW()),
 ('pos','P3','+918888822222','anita@mail.com',0,'anita rao','560001',15000,9,'Apparel','<18',NOW()),
 ('ecommerce','E1','+919876543210','priya.s@gmail.com',1,'priya sharma','641001',7000,4,'Apparel','25-34',NOW()),
 ('ecommerce','E2',NULL,'rahul.k@mail.com',0,'rahul kumar','600001',3000,2,'Electronics','35-44',NOW()),
 ('loyalty','M100','+919876543210',NULL,0,'priya sharma','641001',0,3,NULL,NULL,NOW());

INSERT INTO golden_profile (golden_id, mobile, email, name, first_seen, last_seen, total_spend_12m, visits_12m, favourite_category, age_band) VALUES
 ('G-0001','+919876543210','priya.s@gmail.com','priya sharma',NOW(),NOW(),12200,13,'Apparel','25-34'),
 ('G-0002','+919000011111','rahul@mail.com','rahul kumar',NOW(),NOW(),12000,8,'Electronics','35-44'),
 ('G-0003','+918888822222','anita@mail.com','anita rao',NOW(),NOW(),15000,9,'Apparel','<18'),
 ('G-0004',NULL,'rahul.k@mail.com','rahul kumar',NOW(),NOW(),3000,2,'Electronics','35-44');

INSERT INTO identity_link (source_system, source_id, golden_id, match_rule, score, linked_at) VALUES
 ('pos','P1','G-0001','mobile',1,NOW()), ('ecommerce','E1','G-0001','mobile',1,NOW()),
 ('loyalty','M100','G-0001','mobile',1,NOW()), ('pos','P2','G-0002','seed',1,NOW()),
 ('pos','P3','G-0003','seed',1,NOW()), ('ecommerce','E2','G-0004','seed',1,NOW());

INSERT INTO review_item (a_system, a_id, b_system, b_id, score, status, created_at) VALUES
 ('ecommerce','E2','pos','P2',0.8,'pending',NOW());

INSERT INTO consent (golden_id, purpose, granted, source, changed_at) VALUES
 ('G-0001','marketing_email',1,'seed',NOW());

-- Transaction demo: force an error, roll back, verify nothing changed.
START TRANSACTION;
UPDATE identity_link SET golden_id = 'G-0004' WHERE source_system = 'ecommerce' AND source_id = 'E1';
SELECT golden_id, COUNT(*) AS links FROM identity_link GROUP BY golden_id;   -- shows the change
INSERT INTO consent (golden_id, purpose, granted, changed_at) VALUES ('G-0001','bogus',1,NOW()); -- fails (CHECK)
ROLLBACK;
SELECT golden_id, COUNT(*) AS links FROM identity_link GROUP BY golden_id;   -- unchanged: G-0001 has 3
