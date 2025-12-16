from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SBTI_FILE = PROJECT_ROOT / "data" / "raw" / "sbti_companies.xlsx"
OUT_FILE = PROJECT_ROOT / "data" / "processed" / "sbti_keyword_hits.csv"
OUT_FILE.parent.mkdir(parents=True, exist_ok=True)

# Put the companies you care about here (we’ll expand later)
KEYWORDS = [
    "exxon", "chevron", "microsoft", "jpmorgan", "wells fargo", "ups", "costco",
    "berkshire", "valero", "marathon", "oracle", "conocophillips", "lockheed", "goldman"
]

def detect_company_column(df: pd.DataFrame) -> str:
    for c in df.columns:
        cl = c.lower()
        if "company" in cl or "account" in cl or "organisation" in cl or "organization" in cl:
            return c
    raise ValueError("Could not detect company column in SBTi file.")

def main():
    sbti = pd.read_excel(SBTI_FILE)
    company_col = detect_company_column(sbti)

    sbti["_name"] = sbti[company_col].astype(str)
    sbti["_name_l"] = sbti["_name"].str.lower()

    hits = []
    for kw in KEYWORDS:
        m = sbti[sbti["_name_l"].str.contains(kw, na=False)].copy()
        m["keyword"] = kw
        hits.append(m[["keyword", "_name"]])

    out = pd.concat(hits, ignore_index=True) if hits else pd.DataFrame(columns=["keyword", "_name"])
    out.to_csv(OUT_FILE, index=False)
    print(f"Saved: {OUT_FILE} ({len(out)} rows)")

if __name__ == "__main__":
    main()
