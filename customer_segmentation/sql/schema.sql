-- RET-CP-04 schema (W4D4). MySQL 8.0.16+ (CHECK constraints are enforced from that version).
-- Use EITHER this file OR `flask db upgrade` on a database, not both.
CREATE DATABASE IF NOT EXISTS retail_cp04 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE retail_cp04;

CREATE TABLE source_record (
  source_system   VARCHAR(20)  NOT NULL,
  source_id       VARCHAR(64)  NOT NULL,
  mobile_norm     VARCHAR(20)  NULL,
  email_norm      VARCHAR(255) NULL,
  email_verified  TINYINT(1)   NOT NULL DEFAULT 0,
  mobile_verified TINYINT(1)   NOT NULL DEFAULT 0,
  name_norm       VARCHAR(255) NOT NULL DEFAULT '',
  postcode        VARCHAR(20)  NOT NULL DEFAULT '',
  spend           DOUBLE       NOT NULL DEFAULT 0,
  visits          INT          NOT NULL DEFAULT 0,
  category        VARCHAR(100) NULL,
  age_band        VARCHAR(10)  NULL,
  loaded_at       DATETIME     NOT NULL,
  PRIMARY KEY (source_system, source_id),
  KEY ix_source_record_mobile_norm (mobile_norm),
  KEY ix_source_record_email_norm (email_norm),
  CONSTRAINT ck_source_record_source_system_valid CHECK (source_system IN ('pos','ecommerce','loyalty')),
  CONSTRAINT ck_source_record_spend_non_negative  CHECK (spend >= 0),
  CONSTRAINT ck_source_record_visits_non_negative CHECK (visits >= 0)
) ENGINE=InnoDB;

CREATE TABLE golden_profile (
  golden_id          VARCHAR(12)  NOT NULL,
  mobile             VARCHAR(20)  NULL,
  email              VARCHAR(255) NULL,
  name               VARCHAR(255) NOT NULL DEFAULT '',
  first_seen         DATETIME     NOT NULL,
  last_seen          DATETIME     NOT NULL,
  total_spend_12m    DOUBLE       NOT NULL DEFAULT 0,
  visits_12m         INT          NOT NULL DEFAULT 0,
  favourite_category VARCHAR(100) NULL,
  age_band           VARCHAR(10)  NULL,
  PRIMARY KEY (golden_id),
  CONSTRAINT ck_golden_profile_spend_non_negative  CHECK (total_spend_12m >= 0),
  CONSTRAINT ck_golden_profile_visits_non_negative CHECK (visits_12m >= 0)
) ENGINE=InnoDB;

CREATE TABLE identity_link (
  source_system VARCHAR(20) NOT NULL,
  source_id     VARCHAR(64) NOT NULL,
  golden_id     VARCHAR(12) NOT NULL,
  match_rule    VARCHAR(30) NOT NULL,
  score         DOUBLE      NOT NULL DEFAULT 1,
  linked_at     DATETIME    NOT NULL,
  PRIMARY KEY (source_system, source_id),
  KEY ix_identity_link_golden_id (golden_id),
  CONSTRAINT fk_identity_link_golden_id_golden_profile
    FOREIGN KEY (golden_id) REFERENCES golden_profile (golden_id),
  CONSTRAINT fk_identity_link_source_system_source_record
    FOREIGN KEY (source_system, source_id) REFERENCES source_record (source_system, source_id),
  CONSTRAINT ck_identity_link_score_range CHECK (score BETWEEN 0 AND 1)
) ENGINE=InnoDB;

CREATE TABLE consent (
  id         INT         NOT NULL AUTO_INCREMENT,
  golden_id  VARCHAR(12) NOT NULL,
  purpose    VARCHAR(30) NOT NULL,
  granted    TINYINT(1)  NOT NULL,
  source     VARCHAR(30) NOT NULL DEFAULT 'api',
  changed_at DATETIME    NOT NULL,
  PRIMARY KEY (id),
  KEY ix_consent_golden_id (golden_id),
  CONSTRAINT fk_consent_golden_id_golden_profile FOREIGN KEY (golden_id) REFERENCES golden_profile (golden_id),
  CONSTRAINT ck_consent_purpose_valid
    CHECK (purpose IN ('marketing_email','marketing_sms','marketing_whatsapp','analytics'))
) ENGINE=InnoDB;

CREATE TABLE segment (
  segment_id     INT          NOT NULL AUTO_INCREMENT,
  name           VARCHAR(120) NOT NULL,
  rule_json      JSON         NOT NULL,
  owner          VARCHAR(60)  NOT NULL DEFAULT 'analyst',
  last_refreshed DATETIME     NULL,
  member_count   INT          NOT NULL DEFAULT 0,
  PRIMARY KEY (segment_id),
  UNIQUE KEY uq_segment_name (name),
  CONSTRAINT ck_segment_member_count_non_negative CHECK (member_count >= 0)
) ENGINE=InnoDB;

CREATE TABLE merge_audit (
  id           INT         NOT NULL AUTO_INCREMENT,
  action       VARCHAR(10) NOT NULL,
  golden_id    VARCHAR(12) NOT NULL,
  source_refs  JSON        NOT NULL,
  performed_by VARCHAR(60) NOT NULL DEFAULT 'system',
  performed_at DATETIME    NOT NULL,
  PRIMARY KEY (id),
  CONSTRAINT ck_merge_audit_action_valid CHECK (action IN ('create','merge','unmerge'))
) ENGINE=InnoDB;

-- Extra table: probable matches waiting for a human decision (F-03).
CREATE TABLE review_item (
  id         INT         NOT NULL AUTO_INCREMENT,
  a_system   VARCHAR(20) NOT NULL,
  a_id       VARCHAR(64) NOT NULL,
  b_system   VARCHAR(20) NOT NULL,
  b_id       VARCHAR(64) NOT NULL,
  score      DOUBLE      NOT NULL,
  status     VARCHAR(10) NOT NULL DEFAULT 'pending',
  created_at DATETIME    NOT NULL,
  decided_at DATETIME    NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_review_item_a_system (a_system, a_id, b_system, b_id),
  CONSTRAINT fk_review_item_a_system_source_record FOREIGN KEY (a_system, a_id)
    REFERENCES source_record (source_system, source_id),
  CONSTRAINT fk_review_item_b_system_source_record FOREIGN KEY (b_system, b_id)
    REFERENCES source_record (source_system, source_id),
  CONSTRAINT ck_review_item_status_valid CHECK (status IN ('pending','accepted','rejected','closed')),
  CONSTRAINT ck_review_item_score_range CHECK (score BETWEEN 0 AND 1)
) ENGINE=InnoDB;

-- Invalid inserts that MySQL must reject (try them):
-- INSERT INTO identity_link VALUES ('pos','NOPE','G-0001','mobile',0.5,NOW());   -- FK: no such source record
-- INSERT INTO consent (golden_id,purpose,granted,changed_at) VALUES ('G-0001','bogus',1,NOW()); -- CHECK
-- INSERT INTO segment (name,rule_json) VALUES ('A','[]'),('A','[]');             -- UNIQUE name
