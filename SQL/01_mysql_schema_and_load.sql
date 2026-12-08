-- ============================================================================
-- Athenura Insurance Claims Analytics - Phase 2
-- File: 01_mysql_schema_and_load.sql
-- Dialect: MySQL 8.0+
-- Purpose:
--   1. Create database and normalized tables for original cleaned data
--      (vehicle_claims_cleaned.csv) and separate synthetic practice data
--      (synthetic_claim_status_supplement.csv).
--   2. Provide LOAD DATA LOCAL INFILE statements and an analytics view.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS athenura_insurance_claims
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE athenura_insurance_claims;

-- ----------------------------------------------------------------------------
-- Table 1: Authentic Cleaned Vehicle Claims (32 original columns + claim_id)
-- Source: Athenura_Phase1_EDA_Final_Submission/vehicle_claims_cleaned.csv
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS vw_claims_full_analytics;
DROP TABLE IF EXISTS synthetic_claim_status_supplement;
DROP TABLE IF EXISTS vehicle_claims_cleaned;

CREATE TABLE vehicle_claims_cleaned (
    claim_id                INT NOT NULL AUTO_INCREMENT,
    Maker                   VARCHAR(100) NOT NULL,
    Genmodel                VARCHAR(120) NOT NULL,
    Genmodel_ID             VARCHAR(50)  NOT NULL,
    Color                   VARCHAR(50)  NOT NULL,
    Reg_year                DECIMAL(6,1) NULL,
    Bodytype                VARCHAR(60)  NOT NULL,
    Runned_Miles            DECIMAL(12,1) NULL,
    Engin_size              VARCHAR(30)  NULL,
    Gearbox                 VARCHAR(40)  NOT NULL,
    Fuel_type               VARCHAR(40)  NOT NULL,
    Price                   DECIMAL(12,2) NOT NULL,
    Seat_num                DECIMAL(5,1) NOT NULL,
    Door_num                DECIMAL(5,1) NULL,
    issue                   VARCHAR(150) NOT NULL,
    issue_id                INT          NOT NULL,
    breakdown_date          DATE         NOT NULL,
    repair_complexity       INT          NOT NULL,
    repair_cost             DECIMAL(12,3) NOT NULL,
    repair_hours            DECIMAL(10,2) NOT NULL,
    Label                   DECIMAL(4,1) NOT NULL,
    category_anomaly        DECIMAL(4,1) NOT NULL,
    repair_date             DATE         NOT NULL,
    processing_days         DECIMAL(8,1) NOT NULL,
    delayed_flag            DECIMAL(4,1) NOT NULL,
    claim_amount            DECIMAL(12,3) NOT NULL,
    claim_size_category     VARCHAR(20)  NOT NULL,
    is_outlier_iqr          TINYINT      NOT NULL,
    zscore_amount           DECIMAL(14,8) NOT NULL,
    anomaly_reason          VARCHAR(100) NOT NULL,
    claim_year              INT          NOT NULL,
    claim_month             INT          NOT NULL,
    is_extreme_repair_hours TINYINT      NOT NULL,
    PRIMARY KEY (claim_id),
    INDEX idx_maker (Maker),
    INDEX idx_year_month (claim_year, claim_month),
    INDEX idx_label (Label),
    INDEX idx_delayed (delayed_flag),
    INDEX idx_outlier_iqr (is_outlier_iqr)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- Table 2: Separate Synthetic Practice Status Supplement (PRD Section 8)
-- Source: Athenura_Phase2_SQL_and_BI_Deliverables/synthetic_claim_status_supplement.csv
-- Note: Kept strictly separate from original cleaned source data.
-- ----------------------------------------------------------------------------
CREATE TABLE synthetic_claim_status_supplement (
    claim_id                  INT NOT NULL,
    synthetic_claim_status    ENUM('Approved', 'Rejected', 'Pending') NOT NULL,
    synthetic_approved_amount DECIMAL(12,2) NULL,
    is_synthetic              TINYINT NOT NULL DEFAULT 1,
    synthetic_label_note      VARCHAR(60) NOT NULL DEFAULT 'SYNTHETIC_PRACTICE_DATA_ONLY',
    PRIMARY KEY (claim_id),
    CONSTRAINT fk_synth_claim
        FOREIGN KEY (claim_id) REFERENCES vehicle_claims_cleaned(claim_id)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- Load Data Instructions (Update paths to match your local machine)
-- Run mysql client with: mysql --local-infile=1 -u root -p
-- ----------------------------------------------------------------------------
/*
SET GLOBAL local_infile = 1;

LOAD DATA LOCAL INFILE 'C:/Users/ishub/Downloads/keshav/Athenura/Project 4/Insurance_Claims_Analysis_Projects/Athenura_Phase1_EDA_Final_Submission/vehicle_claims_cleaned.csv'
INTO TABLE vehicle_claims_cleaned
FIELDS TERMINATED BY ','
OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(
    Maker, Genmodel, Genmodel_ID, Color, @v_Reg_year, Bodytype,
    @v_Runned_Miles, @v_Engin_size, Gearbox, Fuel_type, Price,
    Seat_num, @v_Door_num, issue, issue_id, breakdown_date,
    repair_complexity, repair_cost, repair_hours, Label,
    category_anomaly, repair_date, processing_days, delayed_flag,
    claim_amount, claim_size_category, is_outlier_iqr, zscore_amount,
    anomaly_reason, claim_year, claim_month, is_extreme_repair_hours
)
SET
    Reg_year     = NULLIF(@v_Reg_year, ''),
    Runned_Miles = NULLIF(@v_Runned_Miles, ''),
    Engin_size   = NULLIF(@v_Engin_size, ''),
    Door_num     = NULLIF(@v_Door_num, '');

LOAD DATA LOCAL INFILE 'C:/Users/ishub/Downloads/keshav/Athenura/Project 4/Insurance_Claims_Analysis_Projects/Athenura_Phase2_SQL_and_BI_Deliverables/synthetic_claim_status_supplement.csv'
INTO TABLE synthetic_claim_status_supplement
FIELDS TERMINATED BY ','
OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(
    claim_id, synthetic_claim_status, @v_synth_amt, is_synthetic, synthetic_label_note
)
SET
    synthetic_approved_amount = NULLIF(@v_synth_amt, '');
*/

-- ----------------------------------------------------------------------------
-- Unified Analytics View (Clearly labels synthetic fields)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_claims_full_analytics AS
SELECT
    c.*,
    s.synthetic_claim_status,
    s.synthetic_approved_amount,
    s.is_synthetic,
    s.synthetic_label_note
FROM vehicle_claims_cleaned c
LEFT JOIN synthetic_claim_status_supplement s
    ON c.claim_id = s.claim_id;
