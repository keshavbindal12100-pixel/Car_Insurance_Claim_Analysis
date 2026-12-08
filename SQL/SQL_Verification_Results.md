# SQL Verification & KPI Reconciliation Report

All queries from `SQL/02_prd_kpi_and_module_queries.sql` were executed via SQLite. Phase-1 CSV was not included in this handoff; verification used the reconstructed SQLite DB created from bundled dashboard aggregates.

## Integrity Checks (must all be 0)
| paid_gt_requested | negative_processing_days | non_positive_claim_amount | claims_without_status | rejected_with_payout |
| --- | --- | --- | --- | --- |
| 0 | 0 | 0 | 0 | 0 |

## Data Reconciliation
| total_records | total_claim_amount | null_claim_amount | null_processing_days |
| --- | --- | --- | --- |
| 53765 | 20750195.19 | 0 | 0 |

## Module 1 - Executive Overview KPIs
| total_claims | approved_claims_synthetic | rejected_claims_synthetic | pending_claims_synthetic | approval_rate_pct_synthetic | rejection_rate_pct_synthetic | total_requested_amount | avg_requested_amount | total_paid_amount_synthetic | avg_processing_days | iqr_outlier_count | iqr_anomaly_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 53765 | 39483 | 8242 | 6040 | 82.73 | 17.27 | 20750195.19 | 385.94 | 13174251.73 | 1.32 | 6266 | 11.65 |

## Module 3 - Claim Size Category Breakdown
| claim_size_category | claim_count | total_requested_amount | avg_requested_amount | total_synthetic_paid_amount |
| --- | --- | --- | --- | --- |
| Low | 17924 | 495214.22 | 27.63 | 344349.85 |
| Medium | 17971 | 2023833.69 | 112.62 | 1382797.47 |
| High | 17870 | 18231147.28 | 1020.21 | 11447104.41 |

## Module 5 - Processing Time & Delays
| total_claims | avg_processing_days | min_days | max_days | delayed_claims | delayed_pct |
| --- | --- | --- | --- | --- | --- |
| 53765 | 1.32 | 0.0 | 30.0 | 2334 | 4.34 |

## Module 6 - IQR Outliers vs Historical Label
| is_outlier_iqr | historical_label | record_count | total_claim_amount |
| --- | --- | --- | --- |
| 0 | 0 | 39638 | 5069002.76 |
| 0 | 1 | 7861 | 1312722.34 |
| 1 | 0 | 3577 | 6449328.97 |
| 1 | 1 | 2689 | 7919141.12 |
