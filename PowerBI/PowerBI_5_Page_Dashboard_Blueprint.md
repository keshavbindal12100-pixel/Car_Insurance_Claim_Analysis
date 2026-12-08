# Athenura Insurance Claims Analytics — Power BI 5-Page Dashboard Blueprint

This blueprint maps directly to **PRD Section 7 (Dashboard Pages)** and uses the exact measures in `DAX_Measures.dax`, the data model from `PowerQuery_Load_Script.m`, and the theme in `Athenura_Theme.json`.

---

## Data Model & Relationships
1. Load `vehicle_claims_cleaned` (53,765 rows, 32 authentic cols + `claim_id`).
2. Load `synthetic_claim_status_supplement` (53,765 rows, `claim_id`, `synthetic_claim_status`, `synthetic_approved_amount`, `is_synthetic`).
3. Create a **1-to-1** relationship on `claim_id`.
4. **PRD Compliance Banner:** Add a subtle footer note on Pages 1–2: *"Note: Claim Approval/Rejection/Pending status and Paid Amounts are clearly labelled synthetic practice data; all other metrics come directly from vehicle_claims_cleaned.csv."*

---

## Page 1: Executive Overview
- **Top KPI Cards (5):**
  1. `Total Claims` (`53,765`)
  2. `Claim Approval Rate % (Synthetic)` (Pending excluded)
  3. `Claim Rejection Rate % (Synthetic)` (Pending excluded)
  4. `Pending Claims (Synthetic)`
  5. `Total Claim Amount (Requested)` (`£20,750,194.71`) + `Total Paid Amount (Synthetic)`
- **Visuals:**
  - **Line Chart:** Monthly/Yearly Claim Volume & Total Claim Amount (`claim_year`, `claim_month`).
  - **Bar Chart:** Top 10 Vehicle Makers by `Total Claim Amount (Requested)`.
  - **Donut Chart:** Claims by `claim_size_category` (`Low`, `Medium`, `High`).
- **Slicers:** `claim_year`, `Maker`, `Bodytype`.

---

## Page 2: Claims Status Analysis
- **Top KPI Cards (4):** `Approved Claims (Synthetic)`, `Rejected Claims (Synthetic)`, `Pending Claims (Synthetic)`, `Decided Claims (Synthetic)`.
- **Visuals:**
  - **100% Stacked Bar Chart:** `synthetic_claim_status` breakdown by `Maker` (Top 10).
  - **Clustered Column Chart:** `synthetic_claim_status` by `claim_size_category` (`Low`, `Medium`, `High`).
  - **Line Chart:** `Claim Approval Rate % (Synthetic)` & `Claim Rejection Rate % (Synthetic)` over `claim_year`.
  - **Matrix Table:** `Bodytype` × `synthetic_claim_status` with `Total Claim Amount (Requested)` and `Total Paid Amount (Synthetic)`.

---

## Page 3: Claim Amount Analysis
- **Top KPI Cards (4):** `Total Claim Amount (Requested)`, `Average Claim Amount (Requested)` (`£385.94`), `Median Claim Amount (Requested)` (`£99.98`), `Max Claim Amount (Requested)`.
- **Visuals:**
  - **Column Chart:** Distribution of `claim_amount` across `claim_size_category` (`Low ≤ £69.95`, `Medium £69.96–£149.95`, `High > £149.95`).
  - **Horizontal Bar Chart:** Top 10 Mechanical `issue`s by `Total Claim Amount (Requested)`.
  - **Clustered Bar Chart:** `Average Claim Amount (Requested)` by `Fuel_type` and `Bodytype`.
  - **Scatter Chart:** `repair_hours` vs `claim_amount` colored by `repair_complexity`.

---

## Page 4: Processing Time Analysis
- **Top KPI Cards (4):** `Average Processing Time (Days)`, `Delayed Claims (>7 Days)` (`2,334`), `Delayed Claims %` (`4.34%`), `Max Processing Time`.
- **Visuals:**
  - **Column Chart:** Distribution of `processing_days` (0 to 32 days).
  - **Line + Column Combo Chart:** `Total Claims` vs `Average Processing Time (Days)` by `claim_year` / `claim_month`.
  - **Bar Chart:** `Delayed Claims %` by `Maker` (Top 10) and `repair_complexity`.
  - **Table:** Delayed Claims (`delayed_flag = 1`) sorted by `processing_days` descending.

---

## Page 5: Anomaly Analysis
- **Important PRD Banner:** *"Statistical flags indicate unusual records for human review only — they do NOT prove fraud."*
- **Top KPI Cards (4):** `IQR Outlier Claims` (`6,266`), `Anomaly Percentage % (IQR)` (`11.65%`), `High Z-Score Claims (z > 3)` (`310`), `Extreme Repair Hours Claims (>1000h)` (`552`).
- **Visuals:**
  - **Stacked Bar Chart:** `anomaly_reason` (`Normal`, `High Claim Amount (IQR)`, `High Claim Amount (IQR) + High Z-Score`) split by `Historical Label=1` vs `Label=0` (showing 57.1% of IQR outliers are normal repairs).
  - **Scatter Chart:** `claim_amount` vs `zscore_amount` highlighting `is_outlier_iqr = 1`.
  - **Detailed Review Table:** `claim_id`, `Maker`, `Genmodel`, `issue`, `claim_amount`, `repair_hours`, `processing_days`, `zscore_amount`, `anomaly_reason`, `Label` — filtered to `is_outlier_iqr = 1 OR is_extreme_repair_hours = 1`.
