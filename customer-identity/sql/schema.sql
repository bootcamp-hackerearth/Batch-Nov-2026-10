CREATE DATABASE IF NOT EXISTS customer_identity;
USE customer_identity;

CREATE TABLE IF NOT EXISTS source_record (
    source_system  VARCHAR(20)  NOT NULL,   -- pos, ecom or loyalty
    source_id      VARCHAR(100) NOT NULL,   -- id inside that source system
    mobile_norm    VARCHAR(16)  NULL,       -- E.164 like +919876543210, or null
    email_norm     VARCHAR(255) NULL,       -- lower case, trimmed, or null
    email_verified TINYINT(1)   NOT NULL DEFAULT 0,  -- MySQL has no real BOOLEAN: 0 = no, 1 = yes
    name_norm      VARCHAR(150) NULL,       -- upper case, punctuation removed
    postcode       VARCHAR(10)  NULL,
    loaded_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

-- composite primary key: the pair must be unique
    PRIMARY KEY (source_system, source_id),

-- constraint: only the 3 allowed sources
    CONSTRAINT ck_source_system CHECK (source_system IN ('pos', 'ecom', 'loyalty')),

-- indexes for matching 
    INDEX idx_source_record_mobile   (mobile_norm),
    INDEX idx_source_record_email    (email_norm),
    INDEX idx_source_record_postcode (postcode)
);


-- Data Definition Language (CREATE/ALTER/DROP).
-- This file builds the raw "source_record" table