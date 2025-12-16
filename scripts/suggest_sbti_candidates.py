from pathlib import Path
import pandas as pd
import re
from rapidfuzz import process, fuzz

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROC_DIR = PROJECT_ROOT / "data" / "processed"
PROC_DIR.mkdir(parents=True, exist_ok=True)

SBTI_FILE = RAW_DIR / "sbti_companies.xlsx"
UNMATCHED_FILE = PROC_DIR / "sbti_fortune100_unmatched.csv"

STOPWORDS = {
    "inc", "incorporated", "corp", "corporation", "company", "co", "ltd", "limited",
    "plc", "llc", "group", "holdings", "holding", "the", "and", "&", "services",
    "international", "industries", "systems", "solutions", "technologies", "technology",
    "ag", "sa", "nv", "spa", "srl", "pte"
}

def normalize_text(s: str) -> str:
    s = "" if pd.isna(s) else str(s).lower()
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def main():
    sbti = pd.read_excel(SBTI_FILE)
    # detect company column
    company_col = None
    for c in sbti.columns:
        cl = c.lower()
        if "company" in cl or "account" in cl or "organisation" in cl or "organization" in cl:
            company_col = c
            break
    if company_col is None:
        raise ValueError("Could not detect company column in SBTi file.")

    sbti["company_raw"] = sbti[company_col].astype(str)
    sbti["company_norm"] = sbti["company_raw"].map(normalize_text)
    choices = sbti["company_norm"].tolist()

    unmatched = pd.read_csv(UNMATCHED_FILE)
    out_rows = []

    for _, r in unmatched.iterrows():
        name = r["company_f100"]
        q = normalize_text(name)
        cands = process.extract(q, choices, scorer=fuzz.token_set_ratio, limit=10)
        for rank, (cand_norm, score, idx) in enumerate(cands, start=1):
            out_rows.append({
                "company_f100": name,
                "candidate_rank": rank,
                "candidate_score": score,
                "sbti_company_candidate": sbti.iloc[idx]["company_raw"],
            })

    out = pd.DataFrame(out_rows)
    out_path = PROC_DIR / "sbti_candidate_suggestions.csv"
    out.to_csv(out_path, index=False)
    print("Saved:", out_path)

if __name__ == "__main__":
    main()
