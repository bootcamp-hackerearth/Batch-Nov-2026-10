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