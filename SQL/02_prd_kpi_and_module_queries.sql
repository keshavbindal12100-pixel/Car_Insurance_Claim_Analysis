-- ============================================================================
-- Athenura Insurance Claims Analytics - Phase 2
-- File: 02_prd_kpi_and_module_queries.sql
-- Dialect: MySQL 8.0+ (also compatible with SQLite for local verification)
-- Purpose: Complete SQL queries covering all 6 PRD Modules, KPIs, and
--          Data Quality Reconciliation.
-- ============================================================================

USE athenura_insurance_claims;

-- ============================================================================
-- 0. DATA QUALITY & RECONCILIATION AUDIT
-- ============================================================================
SELECT
    COUNT(*) AS total_records,
    ROUND(SUM(claim_amount), 2) AS total_claim_amount,
    SUM(CASE WHEN Door_num IS NULL THEN 1 ELSE 0 END) AS null_door_num,
    SUM(CASE WHEN Runned_Miles IS NULL THEN 1 ELSE 0 END) AS null_runned_miles,
    SUM(CASE WHEN Engin_size IS NULL THEN 1 ELSE 0 END) AS null_engin_size,
    SUM(CASE WHEN Reg_year IS NULL THEN 1 ELSE 0 END) AS null_reg_year
FROM vehicle_claims_cleaned;

-- ============================================================================
-- 1. MODULE 1: CLAIMS OVERVIEW ANALYTICS (Executive KPIs)
-- Note: Status/Paid metrics come from the separate synthetic practice table.
-- ============================================================================
SELECT
    COUNT(*) AS total_claims,
    SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END) AS approved_claims_synthetic,
    SUM(CASE WHEN s.synthetic_claim_status = 'Rejected' THEN 1 ELSE 0 END) AS rejected_claims_synthetic,
    SUM(CASE WHEN s.synthetic_claim_status = 'Pending'  THEN 1 ELSE 0 END) AS pending_claims_synthetic,
    ROUND(
        100.0 * SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN s.synthetic_claim_status IN ('Approved', 'Rejected') THEN 1 ELSE 0 END), 0),
        2
    ) AS claim_approval_rate_pct_synthetic,
    ROUND(
        100.0 * SUM(CASE WHEN s.synthetic_claim_status = 'Rejected' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN s.synthetic_claim_status IN ('Approved', 'Rejected') THEN 1 ELSE 0 END), 0),
        2
    ) AS claim_rejection_rate_pct_synthetic,
    ROUND(SUM(c.claim_amount), 2) AS total_requested_claim_amount,
    ROUND(AVG(c.claim_amount), 2) AS avg_requested_claim_amount,
    ROUND(SUM(s.synthetic_approved_amount), 2) AS total_paid_amount_synthetic,
    ROUND(AVG(c.processing_days), 2) AS avg_processing_days,
    ROUND(100.0 * SUM(c.is_outlier_iqr) / COUNT(*), 2) AS iqr_anomaly_pct
FROM vehicle_claims_cleaned c
LEFT JOIN synthetic_claim_status_supplement s
    ON c.claim_id = s.claim_id;

-- ============================================================================
-- 2. MODULE 2: CLAIM APPROVAL ANALYSIS (By Maker & Year - Synthetic Practice)
-- PRD Rule: Pending claims excluded from decided claims denominator.
-- ============================================================================
SELECT
    c.Maker,
    COUNT(*) AS total_claims,
    SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END) AS approved_claims,
    SUM(CASE WHEN s.synthetic_claim_status = 'Rejected' THEN 1 ELSE 0 END) AS rejected_claims,
    SUM(CASE WHEN s.synthetic_claim_status = 'Pending'  THEN 1 ELSE 0 END) AS pending_claims,
    ROUND(
        100.0 * SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN s.synthetic_claim_status IN ('Approved', 'Rejected') THEN 1 ELSE 0 END), 0),
        2
    ) AS approval_rate_pct,
    ROUND(
        100.0 * SUM(CASE WHEN s.synthetic_claim_status = 'Rejected' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN s.synthetic_claim_status IN ('Approved', 'Rejected') THEN 1 ELSE 0 END), 0),
        2
    ) AS rejection_rate_pct
FROM vehicle_claims_cleaned c
JOIN synthetic_claim_status_supplement s
    ON c.claim_id = s.claim_id
GROUP BY c.Maker
ORDER BY total_claims DESC
LIMIT 15;

-- Approval trend by claim_year
SELECT
    c.claim_year,
    COUNT(*) AS total_claims,
    SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END) AS approved_claims,
    SUM(CASE WHEN s.synthetic_claim_status = 'Rejected' THEN 1 ELSE 0 END) AS rejected_claims,
    SUM(CASE WHEN s.synthetic_claim_status = 'Pending'  THEN 1 ELSE 0 END) AS pending_claims,
    ROUND(
        100.0 * SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN s.synthetic_claim_status IN ('Approved', 'Rejected') THEN 1 ELSE 0 END), 0),
        2
    ) AS approval_rate_pct
FROM vehicle_claims_cleaned c
JOIN synthetic_claim_status_supplement s
    ON c.claim_id = s.claim_id
GROUP BY c.claim_year
ORDER BY c.claim_year;

-- ============================================================================
-- 3. MODULE 3: CLAIM AMOUNT ANALYSIS (Requested vs. Synthetic Paid)
-- ============================================================================
SELECT
    c.claim_size_category,
    COUNT(*) AS claim_count,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM vehicle_claims_cleaned), 2) AS pct_of_claims,
    ROUND(SUM(c.claim_amount), 2) AS total_requested_amount,
    ROUND(AVG(c.claim_amount), 2) AS avg_requested_amount,
    ROUND(MIN(c.claim_amount), 2) AS min_requested_amount,
    ROUND(MAX(c.claim_amount), 2) AS max_requested_amount,
    ROUND(SUM(s.synthetic_approved_amount), 2) AS total_synthetic_paid_amount
FROM vehicle_claims_cleaned c
LEFT JOIN synthetic_claim_status_supplement s
    ON c.claim_id = s.claim_id
GROUP BY c.claim_size_category
ORDER BY avg_requested_amount ASC;

-- ============================================================================
-- 4. MODULE 4: VEHICLE CATEGORY ANALYSIS (Maker, Bodytype, Fuel_type, Issue)
-- ============================================================================
-- 4a. Top 10 Vehicle Makers by Claim Volume & Loss Exposure
SELECT
    Maker,
    COUNT(*) AS claim_count,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM vehicle_claims_cleaned), 2) AS share_of_claims_pct,
    ROUND(SUM(claim_amount), 2) AS total_claim_amount,
    ROUND(AVG(claim_amount), 2) AS avg_claim_amount,
    ROUND(AVG(processing_days), 2) AS avg_processing_days
FROM vehicle_claims_cleaned
GROUP BY Maker
ORDER BY claim_count DESC
LIMIT 10;

-- 4b. Bodytype Comparison
SELECT
    Bodytype,
    COUNT(*) AS claim_count,
    ROUND(SUM(claim_amount), 2) AS total_claim_amount,
    ROUND(AVG(claim_amount), 2) AS avg_claim_amount
FROM vehicle_claims_cleaned
GROUP BY Bodytype
ORDER BY claim_count DESC;

-- 4c. Fuel Type Comparison
SELECT
    Fuel_type,
    COUNT(*) AS claim_count,
    ROUND(SUM(claim_amount), 2) AS total_claim_amount,
    ROUND(AVG(claim_amount), 2) AS avg_claim_amount
FROM vehicle_claims_cleaned
GROUP BY Fuel_type
ORDER BY claim_count DESC;

-- 4d. Top 10 Mechanical Issues by Total Claim Cost
SELECT
    issue,
    COUNT(*) AS claim_count,
    ROUND(SUM(claim_amount), 2) AS total_claim_amount,
    ROUND(AVG(claim_amount), 2) AS avg_claim_amount,
    ROUND(AVG(repair_hours), 2) AS avg_repair_hours
FROM vehicle_claims_cleaned
GROUP BY issue
ORDER BY total_claim_amount DESC
LIMIT 10;

-- ============================================================================
-- 5. MODULE 5: CLAIM PROCESSING TIME ANALYSIS
-- ============================================================================
-- 5a. Overall Processing Time & Delayed Claims (> 7 days)
SELECT
    COUNT(*) AS total_claims,
    ROUND(AVG(processing_days), 2) AS avg_processing_days,
    MIN(processing_days) AS min_processing_days,
    MAX(processing_days) AS max_processing_days,
    SUM(CASE WHEN delayed_flag = 1 THEN 1 ELSE 0 END) AS delayed_claims_count,
    ROUND(100.0 * SUM(CASE WHEN delayed_flag = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS delayed_claims_pct
FROM vehicle_claims_cleaned;

-- 5b. Processing Time Trend by Year & Month (2018 Telemetry Surge Included)
SELECT
    claim_year,
    claim_month,
    COUNT(*) AS claim_count,
    ROUND(AVG(processing_days), 2) AS avg_processing_days,
    SUM(CASE WHEN delayed_flag = 1 THEN 1 ELSE 0 END) AS delayed_claims
FROM vehicle_claims_cleaned
GROUP BY claim_year, claim_month
ORDER BY claim_year, claim_month;

-- ============================================================================
-- 6. MODULE 6: UNUSUAL CLAIMS ANALYSIS (Review Flags Only - NOT Fraud Proof)
-- ============================================================================
-- 6a. Anomaly Summary Breakdown
SELECT
    anomaly_reason,
    COUNT(*) AS record_count,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM vehicle_claims_cleaned), 2) AS pct_of_portfolio,
    ROUND(SUM(claim_amount), 2) AS total_claim_amount,
    ROUND(AVG(claim_amount), 2) AS avg_claim_amount
FROM vehicle_claims_cleaned
GROUP BY anomaly_reason
ORDER BY record_count DESC;

-- 6b. IQR Outlier vs Historical Label Cross-Tab (Proving Outlier != Fraud)
SELECT
    is_outlier_iqr,
    CAST(Label AS SIGNED) AS historical_label,
    COUNT(*) AS record_count,
    ROUND(SUM(claim_amount), 2) AS total_claim_amount,
    ROUND(AVG(claim_amount), 2) AS avg_claim_amount
FROM vehicle_claims_cleaned
GROUP BY is_outlier_iqr, CAST(Label AS SIGNED)
ORDER BY is_outlier_iqr, historical_label;

-- 6c. Top 25 High-Priority Records Flagged for Human Review
SELECT
    claim_id,
    Maker,
    Genmodel,
    issue,
    claim_amount,
    repair_hours,
    processing_days,
    is_outlier_iqr,
    ROUND(zscore_amount, 2) AS zscore_amount,
    is_extreme_repair_hours,
    anomaly_reason,
    CAST(Label AS SIGNED) AS historical_label
FROM vehicle_claims_cleaned
WHERE is_outlier_iqr = 1
   OR is_extreme_repair_hours = 1
ORDER BY claim_amount DESC, repair_hours DESC
LIMIT 25;
