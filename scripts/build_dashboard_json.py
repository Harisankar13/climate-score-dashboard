from pathlib import Path
import os
import json
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split


# -------------------------------------------------------------------
# Paths + MODE
# -------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_MODE = os.getenv("DATA_MODE", "real").lower().strip()
if DATA_MODE == "demo":
    DATA_FILE = PROJECT_ROOT / "data" / "processed" / "final_dataset_synth.csv"
    SOURCE_LABEL = "DEMO dataset (synthetic): SBTi-like + yfinance-like"
else:
    DATA_FILE = PROJECT_ROOT / "data" / "processed" / "final_dataset.csv"
    SOURCE_LABEL = "REAL dataset: SBTi + Yahoo Finance (yfinance)"

OUT_DIR = PROJECT_ROOT / "web_kpi" / "web_shared"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_JSON = OUT_DIR / "dashboard_data.json"


# -------------------------------------------------------------------
# Helpers
# -------------------------------------------------------------------
def money_short(x):
    if x is None or pd.isna(x):
        return None, ""
    x = float(x)
    ax = abs(x)
    if ax >= 1e12:
        return round(x / 1e12, 3), "T"
    if ax >= 1e9:
        return round(x / 1e9, 3), "B"
    if ax >= 1e6:
        return round(x / 1e6, 3), "M"
    return round(x, 3), ""

def replace_nan(obj):
    if isinstance(obj, float):
        if pd.isna(obj) or obj in (float("inf"), float("-inf")):
            return None
        return obj
    if isinstance(obj, dict):
        return {k: replace_nan(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [replace_nan(v) for v in obj]
    return obj


# -------------------------------------------------------------------
# ML: RF probabilities for all rows + honest AUC via split
# -------------------------------------------------------------------
def train_rf_with_probs_and_auc(df: pd.DataFrame):
    numeric_features = ["market_cap", "revenue_latest", "capex_latest", "capex_intensity"]
    categorical_features = ["sector"]

    X = df[numeric_features + categorical_features].copy()
    y = df["sbti_present"].astype(int)

    numeric_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median")),
    ])

    categorical_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])

    preprocessor = ColumnTransformer(transformers=[
        ("num", numeric_transformer, numeric_features),
        ("cat", categorical_transformer, categorical_features),
    ])

    model = RandomForestClassifier(
        n_estimators=400,
        random_state=42,
        class_weight="balanced",
        n_jobs=-1,
    )

    pipe = Pipeline(steps=[
        ("preprocessor", preprocessor),
        ("model", model),
    ])

    # Honest AUC
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42,
        stratify=y if y.nunique() > 1 else None
    )
    pipe.fit(X_train, y_train)

    if y_test.nunique() < 2:
        auc = None
    else:
        test_probs = pipe.predict_proba(X_test)[:, 1]
        auc = float(roc_auc_score(y_test, test_probs))

    # Fit on full data for dashboard probabilities
    pipe.fit(X, y)
    probs_all = pipe.predict_proba(X)[:, 1]

    return probs_all, auc


def main():
    print(f"Loading dataset ({DATA_MODE})...")
    if not DATA_FILE.exists():
        raise FileNotFoundError(f"Missing DATA_FILE: {DATA_FILE}")

    df = pd.read_csv(DATA_FILE)

    # Basic cleaning
    df["sector"] = df["sector"].fillna("Unknown")
    df["industry"] = df["industry"].fillna("Unknown")
    df["capex_latest"] = df["capex_latest"].fillna(0)

    # Train ML model & get probabilities
    print("Training Random Forest model...")
    probs, auc = train_rf_with_probs_and_auc(df)
    df["sbti_prob_rf"] = probs

    # KPIs
    total_companies = int(len(df))
    sbti_yes = int((df["sbti_present"] == 1).sum())
    sbti_rate = (sbti_yes / total_companies) if total_companies else 0

    rev_med = df["revenue_latest"].median()
    mc_med = df["market_cap"].median()
    capex_med = df["capex_latest"].median()

    # Sector breakdown (optional future use)
    sector_counts = (
        df.groupby(["sector", "sbti_present"])
        .size()
        .reset_index(name="count")
        .assign(sbti_label=lambda x: x["sbti_present"].map({1: "Has SBTi target", 0: "No SBTi target"}))
        .to_dict(orient="records")
    )

    # Company-level records
    companies = df[[
        "company", "ticker", "sector", "industry",
        "sbti_present", "revenue_latest", "market_cap",
        "capex_latest", "capex_intensity", "sbti_prob_rf"
    ]].to_dict(orient="records")

    payload = {
        "meta": {
                "source": SOURCE_LABEL,
                "rows": total_companies,
                "mode": ("Demo (synthetic)" if DATA_MODE == "demo" else "Real data"),
        },
        "kpi": {
            "total_companies": total_companies,
            "sbti_yes": sbti_yes,
            "sbti_rate_percent": round(sbti_rate * 100, 2),
            "rf_auc": (round(auc, 3) if auc is not None else None),
            "median_revenue": {"value": money_short(rev_med)[0], "unit": money_short(rev_med)[1]},
            "median_market_cap": {"value": money_short(mc_med)[0], "unit": money_short(mc_med)[1]},
            "median_capex": {"value": money_short(capex_med)[0], "unit": money_short(capex_med)[1]},
        },
        "sector_counts": sector_counts,
        "companies": companies,
    }

    payload = replace_nan(payload)
    OUT_JSON.write_text(json.dumps(payload, indent=2, allow_nan=False))
    print(f"Saved dashboard JSON → {OUT_JSON}")

if __name__ == "__main__":
    main()