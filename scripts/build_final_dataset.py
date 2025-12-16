from pathlib import Path
import pandas as pd
import os

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROC_DIR = PROJECT_ROOT / "data" / "processed"
PROC_DIR.mkdir(parents=True, exist_ok=True)

TICKERS_FILE = RAW_DIR / "tickers.csv"
SBTI_GOOD_FILE = PROC_DIR / "sbti_fortune100_good.csv"
YF_FILE = PROC_DIR / "yfinance_financials.csv"

OUT_FINAL = PROC_DIR / "final_dataset.csv"
OUT_QC = PROC_DIR / "final_dataset_qc_summary.csv"

print("CWD:", os.getcwd())
print("PROJECT_ROOT:", PROJECT_ROOT)

def detect_target_column(sbti: pd.DataFrame) -> str | None:
    """
    Heuristic: pick a column that likely represents target validation / status.
    We'll use it if present; otherwise we just create sbti_present.
    """
    candidates = [
        "Target Status", "Target status", "Status",
        "Validation status", "Validation Status",
        "SBTi status", "SBTi Status",
        "Near-term target status", "Near term target status",
        "Near-term Status", "Near term Status"
    ]
    for c in candidates:
        if c in sbti.columns:
            return c
    # fallback: any column containing both "target" and "status"
    for c in sbti.columns:
        cl = c.lower()
        if "target" in cl and "status" in cl:
            return c
    return None

def main():
    # Load inputs
    tickers = pd.read_csv(TICKERS_FILE)
    yf = pd.read_csv(YF_FILE)

    if not SBTI_GOOD_FILE.exists():
        # If missing, create empty df (project still builds)
        sbti_good = pd.DataFrame(columns=["ticker", "company_f100"])
    else:
        sbti_good = pd.read_csv(SBTI_GOOD_FILE)

    # Standardize key
    tickers["ticker"] = tickers["ticker"].astype(str).str.strip()
    yf["ticker"] = yf["ticker"].astype(str).str.strip()
    if "ticker" in sbti_good.columns:
        sbti_good["ticker"] = sbti_good["ticker"].astype(str).str.strip()

    # Base = all tickers (we keep everyone, even if no SBTi)
    df = tickers.merge(yf, on=["ticker", "company"], how="left", suffixes=("", "_yf"))

    # Add SBTi presence
    sbti_tickers = set(sbti_good["ticker"].dropna().astype(str).str.strip().tolist()) if "ticker" in sbti_good.columns else set()
    df["sbti_present"] = df["ticker"].apply(lambda x: 1 if x in sbti_tickers else 0)

    # Optional: bring a target/status column if we can detect it
    target_col = detect_target_column(sbti_good) if len(sbti_good) else None
    if target_col and target_col in sbti_good.columns:
        tmp = sbti_good[["ticker", target_col]].copy()
        tmp = tmp.rename(columns={target_col: "sbti_target_status"})
        df = df.merge(tmp, on="ticker", how="left")
    else:
        df["sbti_target_status"] = None

    # Add derived metrics
    # capex_intensity = capex / revenue (guard divide by 0)
    df["capex_intensity"] = None
    mask = df["capex_latest"].notna() & df["revenue_latest"].notna() & (df["revenue_latest"] != 0)
    df.loc[mask, "capex_intensity"] = df.loc[mask, "capex_latest"] / df.loc[mask, "revenue_latest"]

    # Save final
    df.to_csv(OUT_FINAL, index=False)

    # QC summary
    qc = pd.DataFrame({
        "rows": [len(df)],
        "tickers": [df["ticker"].nunique()],
        "sbti_present_1": [int((df["sbti_present"] == 1).sum())],
        "sbti_present_0": [int((df["sbti_present"] == 0).sum())],
        "missing_market_cap": [int(df["market_cap"].isna().sum())],
        "missing_revenue": [int(df["revenue_latest"].isna().sum())],
        "missing_capex": [int(df["capex_latest"].isna().sum())],
        "missing_sector": [int(df["sector"].isna().sum())],
        "missing_industry": [int(df["industry"].isna().sum())],
        "missing_capex_intensity": [int(df["capex_intensity"].isna().sum())],
    })
    qc.to_csv(OUT_QC, index=False)

    print("\nDone.")
    print("Saved final dataset:", OUT_FINAL)
    print("Saved QC summary:", OUT_QC)
    print("\nQC preview:")
    print(qc.to_string(index=False))

if __name__ == "__main__":
    main()
