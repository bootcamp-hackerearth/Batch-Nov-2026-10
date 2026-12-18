-- =================================================
-- W4D2: golden_profile (one row per real customer)
-- =================================================

CREATE TABLE IF NOT EXISTS golden_profile (
-- UUID is stored as 36 characters of text; MySQL can generate it itself

    golden_id          CHAR(36)      NOT NULL DEFAULT (UUID()),
    mobile             VARCHAR(16)   NULL,        -- E.164
    email              VARCHAR(255)  NULL,
    name               VARCHAR(150)  NULL,
    first_seen         DATE          NULL,
    last_seen          DATE          NULL,
    total_spend_12m    DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    visits_12m         INT           NOT NULL DEFAULT 0,
    favourite_category VARCHAR(100)  NULL,

    PRIMARY KEY (golden_id)
);


-- ========================================================================
-- W4D2: identity_link (which source record belongs to which golden profile)
-- =========================================================================

CREATE TABLE IF NOT EXISTS identity_link (
    golden_id      CHAR(36)     NOT NULL,
    source_system  VARCHAR(20)  NOT NULL,
    source_id      VARCHAR(100) NOT NULL,
    match_rule     VARCHAR(20)  NOT NULL,   -- email, mobile, probabilistic, manual
    score          DECIMAL(4,3) NOT NULL,   -- 1.000 for deterministic matches
    linked_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

-- one source record can be linked to only ONE golden profile
    PRIMARY KEY (source_system, source_id),

-- foreign keys: both sides of the link must really exist
    CONSTRAINT fk_identity_link_golden
        FOREIGN KEY (golden_id) REFERENCES golden_profile (golden_id),
    CONSTRAINT fk_identity_link_source
        FOREIGN KEY (source_system, source_id)
        REFERENCES source_record (source_system, source_id),

    CONSTRAINT ck_identity_link_rule
        CHECK (match_rule IN ('email', 'mobile', 'probabilistic', 'manual')),

-- a score is always between 0 and 1
    CONSTRAINT ck_identity_link_score
        CHECK (score >= 0 AND score <= 1)
);


-- ==============================================
-- W4D3: consent (history of permission changes)
-- ==============================================

CREATE TABLE IF NOT EXISTS consent (
    
    consent_id  INT          NOT NULL AUTO_INCREMENT,
    golden_id   CHAR(36)     NOT NULL,
    purpose     VARCHAR(30)  NOT NULL,   -- marketing_email, marketing_sms, marketing_whatsapp, analytics
    granted     TINYINT(1)   NOT NULL,   -- 1 = allowed, 0 = withdrawn
    source      VARCHAR(20)  NOT NULL,   -- store, web, app, call_centre
    changed_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (consent_id),

    CONSTRAINT fk_consent_golden
        FOREIGN KEY (golden_id) REFERENCES golden_profile (golden_id),
    CONSTRAINT ck_consent_purpose
        CHECK (purpose IN ('marketing_email', 'marketing_sms', 'marketing_whatsapp', 'analytics')),
    CONSTRAINT ck_consent_source
        CHECK (source IN ('store', 'web', 'app', 'call_centre')),

    -- index: "latest consent for this person and purpose" will be searched a lot
    INDEX idx_consent_lookup (golden_id, purpose, changed_at)
);


-- =======================================
-- W4D3: segment (saved rule definitions)
-- =======================================

CREATE TABLE IF NOT EXISTS segment (

    segment_id      CHAR(36)     NOT NULL DEFAULT (UUID()),
    name            VARCHAR(150) NOT NULL,
    rule_json       JSON         NOT NULL,           -- the rule from F-07 (MySQL JSON, not JSONB)
    owner           VARCHAR(100) NULL,
    last_refreshed  DATETIME     NULL,               -- empty until the first refresh
    member_count    INT          NOT NULL DEFAULT 0,

    PRIMARY KEY (segment_id),
    CONSTRAINT ck_segment_member_count CHECK (member_count >= 0)
);


-- ==================================================
-- W4D4: merge_audit (history of merges and unmerges)
-- ==================================================

CREATE TABLE IF NOT EXISTS merge_audit (

    id            CHAR(36)     NOT NULL DEFAULT (UUID()),
    action        VARCHAR(10)  NOT NULL,   -- merge or unmerge
    
    golden_id     CHAR(36)     NOT NULL,
    source_refs   JSON         NOT NULL,   -- which source records were involved
    performed_by  VARCHAR(100) NOT NULL,   -- 'system' or a user id
    performed_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    CONSTRAINT ck_merge_audit_action CHECK (action IN ('merge', 'unmerge')),
    INDEX idx_merge_audit_golden (golden_id)
);


-- ====================================================================
-- W4D5: review_queue (borderline matches waiting for a human decision)
-- ====================================================================

CREATE TABLE IF NOT EXISTS review_queue (

    review_id        CHAR(36)     NOT NULL DEFAULT (UUID()),
    -- notes: pair = the NEW record (a) and the EXISTING record it looks like (b)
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

    -- the same pair can't be queued twice
    CONSTRAINT uq_review_pair
        UNIQUE (source_system_a, source_id_a, source_system_b, source_id_b),
   
    CONSTRAINT ck_review_status
        CHECK (status IN ('open', 'merged', 'kept_separate', 'auto_closed')),
    CONSTRAINT ck_review_score
        CHECK (score >= 0 AND score <= 1),
   
    -- a record can't be compared with itself
    CONSTRAINT ck_review_not_same
        CHECK (NOT (source_system_a = source_system_b AND source_id_a = source_id_b)),

    INDEX idx_review_status (status)
);