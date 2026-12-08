// ============================================================================
// Athenura Insurance Claims Analytics - Phase 2
// File: PowerQuery_Load_Script.m
// Purpose: Power BI Power Query M scripts for loading:
//   1. vehicle_claims_cleaned (Authentic Phase 1 dataset + 1-based claim_id)
//   2. synthetic_claim_status_supplement (Separate synthetic practice table)
// HOW TO USE: In Power BI Desktop -> Home -> Transform data -> New Source -> Blank Query ->
//   Advanced Editor. Paste QUERY 1, name it vehicle_claims_cleaned. Repeat for QUERY 2
//   (remove the /* and */ comment markers first), name it synthetic_claim_status_supplement.
// Update BaseFolderPath (folder that CONTAINS the CSV files) before refreshing.
// ============================================================================

// --- QUERY 1: vehicle_claims_cleaned ---
let
    BaseFolderPath = "C:\Path\To\Your\Project\Folder",
    Source = Csv.Document(
        File.Contents(BaseFolderPath & "\Athenura_Phase1_EDA_Final_Submission\vehicle_claims_cleaned.csv"),
        [Delimiter=",", Columns=32, Encoding=65001, QuoteStyle=QuoteStyle.None]
    ),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    ChangedTypes = Table.TransformColumnTypes(PromotedHeaders, {
        {"Maker", type text},
        {"Genmodel", type text},
        {"Genmodel_ID", type text},
        {"Color", type text},
        {"Reg_year", type number},
        {"Bodytype", type text},
        {"Runned_Miles", type number},
        {"Engin_size", type text},
        {"Gearbox", type text},
        {"Fuel_type", type text},
        {"Price", type number},
        {"Seat_num", type number},
        {"Door_num", type number},
        {"issue", type text},
        {"issue_id", Int64.Type},
        {"breakdown_date", type date},
        {"repair_complexity", Int64.Type},
        {"repair_cost", type number},
        {"repair_hours", type number},
        {"Label", type number},
        {"category_anomaly", type number},
        {"repair_date", type date},
        {"processing_days", type number},
        {"delayed_flag", type number},
        {"claim_amount", type number},
        {"claim_size_category", type text},
        {"is_outlier_iqr", Int64.Type},
        {"zscore_amount", type number},
        {"anomaly_reason", type text},
        {"claim_year", Int64.Type},
        {"claim_month", Int64.Type},
        {"is_extreme_repair_hours", Int64.Type}
    }),
    AddedClaimId = Table.AddIndexColumn(ChangedTypes, "claim_id", 1, 1, Int64.Type)
in
    AddedClaimId


// --- QUERY 2: synthetic_claim_status_supplement ---
/*
let
    BaseFolderPath = "C:\Path\To\Your\Project\Folder",
    Source = Csv.Document(
        File.Contents(BaseFolderPath & "\Athenura_Phase2_Repaired\synthetic_claim_status_supplement.csv"),
        [Delimiter=",", Columns=5, Encoding=65001, QuoteStyle=QuoteStyle.None]
    ),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    ChangedTypes = Table.TransformColumnTypes(PromotedHeaders, {
        {"claim_id", Int64.Type},
        {"synthetic_claim_status", type text},
        {"synthetic_approved_amount", type number},
        {"is_synthetic", Int64.Type},
        {"synthetic_label_note", type text}
    })
in
    ChangedTypes
*/
