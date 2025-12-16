from pathlib import Path
import os
import time
import random
import re
import pandas as pd
import yfinance as yf

# ----------------------------
# Path handling (PyCharm-safe)
# ----------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
OUT_DIR = PROJECT_ROOT / "data" / "processed"
OUT_DIR.mkdir(parents=True, exist_ok=True)

TICKERS_FILE = RAW_DIR / "tickers.csv"
OUT_FILE = OUT_DIR / "yfinance_financials.csv"
LOG_FILE = OUT_DIR / "yfinance_financials_log.csv"

print("CWD:", os.getcwd())
print("PROJECT_ROOT:", PROJECT_ROOT)
print("TICKERS_FILE:", TICKERS_FILE)

# ----------------------------
# Helpers
# ----------------------------
def _to_float(x):
    try:
        if x is None:
            return None
        if pd.isna(x):
            return None
        return float(x)
    except Exception:
        return None

def _norm_label(s: str) -> str:
    s = str(s).strip().lower()
    s = re.sub(r"\s+", " ", s)
    return s

def _extract_latest_line_item_contains(df: pd.DataFrame, needles: list[str]):
    """
    df: statement where index = line items and columns = dates
    returns most recent column (usually first) value for first row whose label contains any needle
    """
    if df is None or getattr(df, "empty", True):
        return None

    idx = [str(x) for x in df.index]
    idx_norm = [_norm_label(x) for x in idx]
    needles_norm = [_norm_label(n) for n in needles]

    for n in needles_norm:
        for row_i, label in enumerate(idx_norm):
            if n in label:
                try:
                    return _to_float(df.iloc[row_i, 0])
                except Exception:
                    return None
    return None

def _get_revenue_usd(t: yf.Ticker):
    # Try annual then quarterly
    for attr in ["income_stmt", "financials", "quarterly_income_stmt", "quarterly_financials"]:
        df = getattr(t, attr, None)
        if df is None:
            continue
        try:
            rev = _extract_latest_line_item_contains(df, ["total revenue", "totalrevenue", "revenue"])
            if rev is not None:
                return rev
        except Exception:
            continue
    return None

def _get_capex_usd(t: yf.Ticker):
    # CapEx row naming varies
    capex_needles = [
        "capital expenditures",
        "capital expenditure",
        "capitalexpenditures",
        "purchase of ppe",
        "purchase of property plant and equipment",
        "payments for property plant and equipment",
        "investments in property plant and equipment",
    ]
    for attr in ["cashflow", "quarterly_cashflow"]:
        df = getattr(t, attr, None)
        if df is None:
            continue
        try:
            capex = _extract_latest_line_item_contains(df, capex_needles)
            if capex is not None:
                return abs(capex)  # often negative
        except Exception:
            continue
    return None

def _get_info_with_retries(ticker: str, logs: list, max_retries: int = 4):
    """
    Yahoo throttles. This retries with backoff + jitter.
    Uses get_info() which is often more reliable than .info in newer yfinance.
    """
    for attempt in range(1, max_retries + 1):
        try:
            t = yf.Ticker(ticker)
            info = {}
            # Prefer get_info if available
            if hasattr(t, "get_info"):
                info = t.get_info() or {}
            else:
                info = t.info or {}

            # If Yahoo blocks, info often comes back empty
            if isinstance(info, dict) and len(info) > 5:
                return t, info

            raise RuntimeError("Empty/partial info response (possible throttling).")

        except Exception as e:
            logs.append({"ticker": ticker, "stage": "get_info", "attempt": attempt, "error": str(e)})
            # backoff with jitter
            sleep_s = (2 ** (attempt - 1)) + random.uniform(0.2, 0.8)
            time.sleep(sleep_s)

    return None, {}

def main():
    if not TICKERS_FILE.exists():
        raise FileNotFoundError(f"Missing: {TICKERS_FILE}")

    tickers_df = pd.read_csv(TICKERS_FILE)
    if not {"company", "ticker"}.issubset(tickers_df.columns):
        raise ValueError("tickers.csv must contain columns: company,ticker")

    results = []
    logs = []

    # Slower baseline delay to reduce blocking
    base_delay = 1.5

    for i, r in tickers_df.iterrows():
        company = str(r["company"])
        ticker = str(r["ticker"]).strip()

        print(f"[{i+1}/{len(tickers_df)}] Fetching: {company} ({ticker})")

        t, info = _get_info_with_retries(ticker, logs, max_retries=4)

        if not info:
            # could not fetch anything reliably
            results.append({
                "company": company,
                "ticker": ticker,
                "market_cap": None,
                "revenue_latest": None,
                "capex_latest": None,
                "sector": None,
                "industry": None,
                "currency": None,
                "country": None,
                "employees": None,
            })
            # small delay anyway
            time.sleep(base_delay + random.uniform(0.1, 0.5))
            continue

        # Extract fields from info
        market_cap = info.get("marketCap")
        sector = info.get("sector")
        industry = info.get("industry")
        currency = info.get("currency")
        country = info.get("country")
        employees = info.get("fullTimeEmployees")

        # Statements can also trigger throttling; wrap safely
        revenue = None
        capex = None
        if t is not None:
            try:
                revenue = _get_revenue_usd(t)
            except Exception as e:
                logs.append({"ticker": ticker, "stage": "revenue_stmt", "attempt": 1, "error": str(e)})

            try:
                capex = _get_capex_usd(t)
            except Exception as e:
                logs.append({"ticker": ticker, "stage": "capex_stmt", "attempt": 1, "error": str(e)})

        results.append({
            "company": company,
            "ticker": ticker,
            "market_cap": _to_float(market_cap),
            "revenue_latest": _to_float(revenue),
            "capex_latest": _to_float(capex),
            "sector": sector,
            "industry": industry,
            "currency": currency,
            "country": country,
            "employees": _to_float(employees),
        })

        # small delay with jitter
        time.sleep(base_delay + random.uniform(0.2, 0.8))

    df = pd.DataFrame(results)
    df.to_csv(OUT_FILE, index=False)

    log_df = pd.DataFrame(logs)
    log_df.to_csv(LOG_FILE, index=False)

    print("\nDone.")
    print(f"Saved: {OUT_FILE} ({len(df)} rows)")
    print(f"Saved log: {LOG_FILE} ({len(log_df)} rows)")
    print("\nMissing counts:")
    print(df[["market_cap", "revenue_latest", "capex_latest", "sector", "industry"]].isna().sum())

if __name__ == "__main__":
    main()
