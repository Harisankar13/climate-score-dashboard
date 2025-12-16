from pathlib import Path
import os
import re
import pandas as pd
from rapidfuzz import process, fuzz

# ----------------------------
# Path handling (PyCharm-safe)
# ----------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
OUT_DIR = PROJECT_ROOT / "data" / "processed"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SBTI_FILE = RAW_DIR / "sbti_companies.xlsx"
TICKERS_FILE = RAW_DIR / "tickers.csv"

print("CWD:", os.getcwd())
print("PROJECT_ROOT:", PROJECT_ROOT)
print("SBTI_FILE:", SBTI_FILE)
print("TICKERS_FILE:", TICKERS_FILE)

# ----------------------------
# Matching utilities
# ----------------------------
STOPWORDS = {
    "inc", "incorporated", "corp", "corporation", "company", "co", "ltd", "limited",
    "plc", "llc", "group", "holdings", "holding", "the", "and", "&", "services",
    "international", "industries", "systems", "solutions", "technologies", "technology",
    "ag", "sa", "nv", "spa", "srl", "pte"
}

def normalize_text(s: str) -> str:
    s = "" if pd.isna(s) else str(s).lower()
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9\s]", " ", s)   # remove punctuation
    s = re.sub(r"\s+", " ", s).strip()
    return s

def tokens(s: str) -> set[str]:
    s = normalize_text(s)
    toks = [t for t in s.split(" ") if t and t not in STOPWORDS]
    # drop very short tokens that cause junk matches
    toks = [t for t in toks if len(t) >= 3]
    return set(toks)

def has_meaningful_overlap(a: str, b: str) -> bool:
    ta, tb = tokens(a), tokens(b)
    # require at least one shared meaningful token
    return len(ta.intersection(tb)) >= 1

def detect_company_column(df: pd.DataFrame) -> str:
    candidates = [
        "Company Name", "Company", "Organization", "Organisation",
        "Account name", "Account Name", "Parent company", "Parent Company"
    ]
    for c in candidates:
        if c in df.columns:
            return c
    for c in df.columns:
        cl = c.lower()
        if "company" in cl or "account" in cl or "organisation" in cl or "organization" in cl:
            return c
    raise ValueError(f"Could not detect company column. Columns: {list(df.columns)}")

# ----------------------------
# Main
# ----------------------------
def main():
    print("\nLoading files...")
    if not SBTI_FILE.exists():
        raise FileNotFoundError(f"Missing file: {SBTI_FILE}")
    if not TICKERS_FILE.exists():
        raise FileNotFoundError(f"Missing file: {TICKERS_FILE}")

    tickers_df = pd.read_csv(TICKERS_FILE)
    if not {"company", "ticker"}.issubset(tickers_df.columns):
        raise ValueError("tickers.csv must have columns: company,ticker")

    sbti = pd.read_excel(SBTI_FILE)
    company_col = detect_company_column(sbti)
    print("Using SBTi company column:", company_col)

    # Build search space
    sbti["company_raw"] = sbti[company_col].astype(str)
    sbti["company_norm"] = sbti["company_raw"].map(normalize_text)
    choices = sbti["company_norm"].tolist()

    rows = []
    for _, r in tickers_df.iterrows():
        f100_name = str(r["company"])
        f100_norm = normalize_text(f100_name)

        # Get top candidates, then apply overlap + score filters
        candidates = process.extract(
            f100_norm,
            choices,
            scorer=fuzz.token_set_ratio,   # better than WRatio for company names
            limit=10
        )

        best = None
        for cand_norm, score, idx in candidates:
            sbti_name = sbti.iloc[idx]["company_raw"]
            if score >= 85 and has_meaningful_overlap(f100_name, sbti_name):
                best = (sbti_name, score, idx)
                break

        if best:
            sbti_name, score, idx = best
            sbti_row = sbti.iloc[idx].to_dict()
            rows.append({
                "company_f100": f100_name,
                "ticker": r["ticker"],
                "sbti_company": sbti_name,
                "match_score": score,
                **sbti_row
            })
        else:
            rows.append({
                "company_f100": f100_name,
                "ticker": r["ticker"],
                "sbti_company": None,
                "match_score": 0
            })

    out_all = pd.DataFrame(rows)
    out_good = out_all[out_all["match_score"] >= 85].copy()

    out_all_path = OUT_DIR / "sbti_fortune100_all_matches.csv"
    out_good_path = OUT_DIR / "sbti_fortune100_good.csv"
    out_unmatched_path = OUT_DIR / "sbti_fortune100_unmatched.csv"

    out_all.to_csv(out_all_path, index=False)
    out_good.to_csv(out_good_path, index=False)
    out_all[out_all["match_score"] == 0].to_csv(out_unmatched_path, index=False)

    print("\nSaved ALL matches: ", out_all_path, f"({len(out_all)} rows)")
    print("Saved GOOD matches:", out_good_path, f"({len(out_good)} rows)")
    print("Saved UNMATCHED:  ", out_unmatched_path, f"({(out_all['match_score']==0).sum()} rows)")

if __name__ == "__main__":
    main()
