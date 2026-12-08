"""
Athenura Insurance Claims Analytics - Phase 2
Separate Synthetic Practice Data Generator (PRD Section 4 & Section 8 Compliant)

Purpose:
  The raw Vehicle Insurance Claims dataset (vehicle_claims_cleaned.csv) does not
  contain claim approval status (Approved/Rejected/Pending) or paid amount columns.
  Per PRD Section 4 & Section 8:
    "If a required field is missing, find a suitable additional dataset or clearly
     labelled synthetic practice data."
    "If synthetic data is added, label it clearly and keep it separate from original
     source data."

  This script reads vehicle_claims_cleaned.csv WITHOUT modifying it and generates a
  separate supplement file: synthetic_claim_status_supplement.csv, linked by 1-based
  claim_id (row order 1..53765).
"""

from pathlib import Path
import numpy as np
import pandas as pd


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    clean_csv = (
        base_dir.parent
        / "Athenura_Phase1_EDA_Final_Submission"
        / "vehicle_claims_cleaned.csv"
    )
    out_csv = base_dir / "synthetic_claim_status_supplement.csv"

    if not clean_csv.exists():
        raise FileNotFoundError(f"Cleaned dataset not found: {clean_csv}")

    df = pd.read_csv(clean_csv)
    n_rows = len(df)
    if n_rows != 53765:
        raise ValueError(f"Expected 53,765 rows, found {n_rows}")

    rng = np.random.default_rng(seed=42)

    # Generate synthetic claim_status:
    # Normal records (Label == 0): ~78% Approved, ~12% Rejected, ~10% Pending
    # Flagged records (Label == 1): ~55% Approved, ~28% Rejected, ~17% Pending
    statuses = np.empty(n_rows, dtype=object)
    is_anom = df["Label"].fillna(0).astype(int).to_numpy() == 1

    normal_idx = np.where(~is_anom)[0]
    anom_idx = np.where(is_anom)[0]

    statuses[normal_idx] = rng.choice(
        ["Approved", "Rejected", "Pending"],
        size=len(normal_idx),
        p=[0.78, 0.12, 0.10],
    )
    statuses[anom_idx] = rng.choice(
        ["Approved", "Rejected", "Pending"],
        size=len(anom_idx),
        p=[0.55, 0.28, 0.17],
    )

    # Generate synthetic_approved_amount:
    # Approved -> 85% to 100% of claim_amount (simulating deductibles/partial payouts)
    # Rejected -> 0.00
    # Pending  -> NaN (not yet decided)
    claim_amt = df["claim_amount"].to_numpy(dtype=float)
    payout_ratio = rng.uniform(0.85, 1.00, size=n_rows)
    approved_amt = np.full(n_rows, np.nan, dtype=float)

    approved_mask = statuses == "Approved"
    rejected_mask = statuses == "Rejected"

    approved_amt[approved_mask] = np.round(claim_amt[approved_mask] * payout_ratio[approved_mask], 2)
    approved_amt[rejected_mask] = 0.0

    supplement = pd.DataFrame(
        {
            "claim_id": np.arange(1, n_rows + 1, dtype=int),
            "synthetic_claim_status": statuses,
            "synthetic_approved_amount": approved_amt,
            "is_synthetic": np.ones(n_rows, dtype=int),
            "synthetic_label_note": "SYNTHETIC_PRACTICE_DATA_ONLY",
        }
    )

    supplement.to_csv(out_csv, index=False)

    # Print verification summary
    counts = supplement["synthetic_claim_status"].value_counts()
    decided = counts.get("Approved", 0) + counts.get("Rejected", 0)
    approval_rate = (counts.get("Approved", 0) / decided) * 100
    rejection_rate = (counts.get("Rejected", 0) / decided) * 100
    total_paid = supplement["synthetic_approved_amount"].sum(skipna=True)

    print(f"Generated: {out_csv}")
    print(f"Rows: {len(supplement):,}")
    print(f"Approved: {counts.get('Approved', 0):,}")
    print(f"Rejected: {counts.get('Rejected', 0):,}")
    print(f"Pending:  {counts.get('Pending', 0):,}")
    print(f"Synthetic Claim Approval Rate (excl. Pending):  {approval_rate:.2f}%")
    print(f"Synthetic Claim Rejection Rate (excl. Pending): {rejection_rate:.2f}%")
    print(f"Total Synthetic Approved/Paid Amount: £{total_paid:,.2f}")


if __name__ == "__main__":
    main()
