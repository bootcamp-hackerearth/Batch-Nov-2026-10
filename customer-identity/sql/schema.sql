-- builds the whole customer_identity database
CREATE DATABASE IF NOT EXISTS customer_identity;
USE customer_identity;

-- W4D1: raw records from each source
CREATE TABLE IF NOT EXISTS source_record (
    source_system  VARCHAR(20)  NOT NULL,
    source_id      VARCHAR(100) NOT NULL,
    mobile_norm    VARCHAR(16)  NULL,
    email_norm     VARCHAR(255) NULL,
    email_verified TINYINT(1)   NOT NULL DEFAULT 0,
    name_norm      VARCHAR(150) NULL,
    postcode       VARCHAR(10)  NULL,
    loaded_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_system, source_id),
    CONSTRAINT ck_source_system CHECK (source_system IN ('pos', 'ecom', 'loyalty')),
    INDEX idx_source_record_mobile   (mobile_norm),
    INDEX idx_source_record_email    (email_norm),
    INDEX idx_source_record_postcode (postcode)
);

-- W4D2 (+ W5D4: age_band): one row per real customer
CREATE TABLE IF NOT EXISTS golden_profile (
    golden_id          CHAR(36)      NOT NULL DEFAULT (UUID()),
    mobile             VARCHAR(16)   NULL,
    email              VARCHAR(255)  NULL,
    name               VARCHAR(150)  NULL,
    first_seen         DATE          NULL,
    last_seen          DATE          NULL,
    total_spend_12m    DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    visits_12m         INT           NOT NULL DEFAULT 0,
    favourite_category VARCHAR(100)  NULL,
    age_band           VARCHAR(10)   NULL,       -- W5D4: band only, never the date of birth (R-07)
    PRIMARY KEY (golden_id),
    CONSTRAINT ck_golden_age_band
        CHECK (age_band IS NULL OR age_band IN ('under_18', '18_24', '25_34', '35_44', '45_54', '55_plus'))
);

-- W4D2: which source record belongs to which golden profile
CREATE TABLE IF NOT EXISTS identity_link (
    golden_id      CHAR(36)     NOT NULL,
    source_system  VARCHAR(20)  NOT NULL,
    source_id      VARCHAR(100) NOT NULL,
    match_rule     VARCHAR(20)  NOT NULL,
    score          DECIMAL(4,3) NOT NULL,
    linked_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_system, source_id),
    CONSTRAINT fk_identity_link_golden
        FOREIGN KEY (golden_id) REFERENCES golden_profile (golden_id),
    CONSTRAINT fk_identity_link_source
        FOREIGN KEY (source_system, source_id)
        REFERENCES source_record (source_system, source_id),
    CONSTRAINT ck_identity_link_rule
        CHECK (match_rule IN ('email', 'mobile', 'probabilistic', 'manual')),
    CONSTRAINT ck_identity_link_score
        CHECK (score >= 0 AND score <= 1)
);

-- W4D3: consent history
CREATE TABLE IF NOT EXISTS consent (
    consent_id  INT          NOT NULL AUTO_INCREMENT,
    golden_id   CHAR(36)     NOT NULL,
    purpose     VARCHAR(30)  NOT NULL,
    granted     TINYINT(1)   NOT NULL,
    source      VARCHAR(20)  NOT NULL,
    changed_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consent_id),
    CONSTRAINT fk_consent_golden
        FOREIGN KEY (golden_id) REFERENCES golden_profile (golden_id),
    CONSTRAINT ck_consent_purpose
        CHECK (purpose IN ('marketing_email', 'marketing_sms', 'marketing_whatsapp', 'analytics')),
    CONSTRAINT ck_consent_source
        CHECK (source IN ('store', 'web', 'app', 'call_centre')),
    INDEX idx_consent_lookup (golden_id, purpose, changed_at)
);

-- W4D3: saved segment rules
CREATE TABLE IF NOT EXISTS segment (
    segment_id      CHAR(36)     NOT NULL DEFAULT (UUID()),
    name            VARCHAR(150) NOT NULL,
    rule_json       JSON         NOT NULL,
    owner           VARCHAR(100) NULL,
    last_refreshed  DATETIME     NULL,
    member_count    INT          NOT NULL DEFAULT 0,
    PRIMARY KEY (segment_id),
    CONSTRAINT ck_segment_member_count CHECK (member_count >= 0)
);

-- W4D4: merge and unmerge history
CREATE TABLE IF NOT EXISTS merge_audit (
    id            CHAR(36)     NOT NULL DEFAULT (UUID()),
    action        VARCHAR(10)  NOT NULL,
    golden_id     CHAR(36)     NOT NULL,
    source_refs   JSON         NOT NULL,
    performed_by  VARCHAR(100) NOT NULL,
    performed_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    CONSTRAINT ck_merge_audit_action CHECK (action IN ('merge', 'unmerge')),
    INDEX idx_merge_audit_golden (golden_id)
);

-- W4D5: borderline matches waiting for a human decision
CREATE TABLE IF NOT EXISTS review_queue (
    review_id        CHAR(36)     NOT NULL DEFAULT (UUID()),
    source_system_a  VARCHAR(20)  NOT NULL,
    source_id_a      VARCHAR(100) NOT NULL,
    source_system_b  VARCHAR(20)  NOT NULL,
    source_id_b      VARCHAR(100) NOT NULL,
    score            DECIMAL(4,3) NOT NULL,
    status           VARCHAR(15)  NOT NULL DEFAULT 'open',
    created_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_by       VARCHAR(100) NULL,
    decided_at       DATETIME     NULL,
    PRIMARY KEY (review_id),
    CONSTRAINT fk_review_record_a
        FOREIGN KEY (source_system_a, source_id_a)
        REFERENCES source_record (source_system, source_id),
    CONSTRAINT fk_review_record_b
        FOREIGN KEY (source_system_b, source_id_b)
        REFERENCES source_record (source_system, source_id),
    CONSTRAINT uq_review_pair
        UNIQUE (source_system_a, source_id_a, source_system_b, source_id_b),
    CONSTRAINT ck_review_status
        CHECK (status IN ('open', 'merged', 'kept_separate', 'auto_closed')),
    CONSTRAINT ck_review_score
        CHECK (score >= 0 AND score <= 1),
    CONSTRAINT ck_review_not_same
        CHECK (NOT (source_system_a = source_system_b AND source_id_a = source_id_b)),
    INDEX idx_review_status (status)
);