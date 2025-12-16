from pathlib import Path
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT_FILE = PROJECT_ROOT / "data" / "processed" / "final_dataset_synth.csv"
OUT_FILE.parent.mkdir(parents=True, exist_ok=True)

SECTORS = {
    "Information Technology": ["Software", "Semiconductors", "IT Services", "Internet Platforms"],
    "Financials": ["Banks", "Insurance", "Asset Management", "Payments"],
    "Industrials": ["Aerospace & Defense", "Machinery", "Transportation", "Professional Services"],
    "Consumer Staples": ["Food & Beverage", "Household Products", "Retail Staples"],
    "Consumer Discretionary": ["Retail Discretionary", "Automotive", "Leisure", "Apparel"],
    "Health Care": ["Pharma", "Biotech", "Health Services", "Medical Devices"],
    "Energy": ["Oil & Gas", "Midstream", "Energy Services", "Renewables"],
    "Utilities": ["Electric Utilities", "Gas Utilities", "Water Utilities"],
    "Materials": ["Chemicals", "Metals & Mining", "Construction Materials"],
    "Communication Services": ["Telecom", "Media", "Entertainment"],
}

SECTOR_CAPEX_INT = {
    "Information Technology": (0.04, 0.03),
    "Financials": (0.02, 0.015),
    "Industrials": (0.06, 0.04),
    "Consumer Staples": (0.04, 0.03),
    "Consumer Discretionary": (0.05, 0.035),
    "Health Care": (0.03, 0.02),
    "Energy": (0.12, 0.07),
    "Utilities": (0.14, 0.08),
    "Materials": (0.08, 0.05),
    "Communication Services": (0.07, 0.05),
}

def sigmoid(x):
    return 1 / (1 + np.exp(-x))

def make_tickers(n):
    letters = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    out = []
    i = 0
    while len(out) < n:
        a = letters[(i // (26*26)) % 26]
        b = letters[(i // 26) % 26]
        c = letters[i % 26]
        out.append(f"{a}{b}{c}")
        i += 1
    return out[:n]

def apply_missing(rng, arr, rate):
    arr = arr.copy()
    mask = rng.random(arr.shape[0]) < rate
    arr[mask] = np.nan
    return arr

def main(n=5000, seed=42):
    rng = np.random.default_rng(seed)

    sectors = list(SECTORS.keys())
    weights = np.array([0.10, 0.12, 0.14, 0.08, 0.10, 0.10, 0.08, 0.06, 0.07, 0.08])
    weights = weights / weights.sum()

    sector_col = rng.choice(sectors, size=n, p=weights)
    industry_col = [rng.choice(SECTORS[s]) for s in sector_col]

    # Revenue: heavy-tail (USD)
    revenue = rng.lognormal(mean=np.log(15e9), sigma=1.0, size=n)

    # Market cap: correlated with revenue (sector multiples + noise)
    multiple_base = {
        "Information Technology": 4.5,
        "Communication Services": 3.5,
        "Health Care": 4.0,
        "Financials": 2.0,
        "Consumer Staples": 2.5,
        "Consumer Discretionary": 2.8,
        "Industrials": 2.2,
        "Materials": 1.8,
        "Energy": 1.6,
        "Utilities": 1.5,
    }
    mult = np.array([multiple_base[s] for s in sector_col]) * rng.lognormal(mean=0, sigma=0.35, size=n)
    market_cap = revenue * mult

    # Capex intensity by sector
    capex_intensity = np.empty(n)
    for i, s in enumerate(sector_col):
        mu, sd = SECTOR_CAPEX_INT[s]
        capex_intensity[i] = np.clip(rng.normal(mu, sd), 0.0, 0.35)

    capex = revenue * capex_intensity * rng.lognormal(mean=0, sigma=0.25, size=n)

    # SBTi presence: probabilistic rule (so ML has signal)
    sector_bias = {
        "Information Technology": 0.8,
        "Health Care": 0.5,
        "Consumer Staples": 0.3,
        "Consumer Discretionary": 0.2,
        "Communication Services": 0.2,
        "Financials": 0.1,
        "Industrials": 0.0,
        "Materials": -0.2,
        "Energy": -0.6,
        "Utilities": -0.7,
    }
    log_rev = np.log10(revenue)
    log_mc = np.log10(market_cap)
    bias = np.array([sector_bias[s] for s in sector_col])

    def calibrate_shift(scores, target_rate=0.45):
        """
        Find a shift 'delta' such that mean(sigmoid(scores + delta)) ~= target_rate.
        Uses binary search; robust across different score scales.
        """
        lo, hi = -15.0, 15.0
        for _ in range(60):
            mid = (lo + hi) / 2
            p = sigmoid(scores + mid).mean()
            if p < target_rate:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    # --- SBTi presence: probabilistic rule (so ML has signal)
    sector_bias = {
        "Information Technology": 0.8,
        "Health Care": 0.5,
        "Consumer Staples": 0.3,
        "Consumer Discretionary": 0.2,
        "Communication Services": 0.2,
        "Financials": 0.1,
        "Industrials": 0.0,
        "Materials": -0.2,
        "Energy": -0.6,
        "Utilities": -0.7,
    }

    log_rev = np.log10(revenue)
    log_mc = np.log10(market_cap)
    bias = np.array([sector_bias[s] for s in sector_col])

    # Better-scaled score (no hard-coded giant negative intercept)
    scores = (
            0.9 * (log_rev - 9.7)  # bigger companies more likely
            + 0.6 * (log_mc - 10.0)  # higher valuation more likely
            - 4.5 * capex_intensity  # very capex-heavy less likely (esp. energy/util)
            + bias
            + rng.normal(0, 0.8, size=n)  # noise -> more realistic spread
    )

    # Calibrate to target adoption rate
    TARGET_ADOPTION = 0.45  # change to 0.35 or 0.55 if you want
    delta = calibrate_shift(scores, target_rate=TARGET_ADOPTION)

    prob = sigmoid(scores + delta)
    sbti_present = (rng.random(n) < prob).astype(int)

    print(
        f"[demo] Target adoption={TARGET_ADOPTION:.2f}, actual={sbti_present.mean():.3f}, prob range=({prob.min():.3f},{prob.max():.3f})")

    # Missingness (like real finance APIs)
    market_cap = apply_missing(rng, market_cap, 0.02)
    revenue = apply_missing(rng, revenue, 0.03)
    capex = apply_missing(rng, capex, 0.05)
    capex_intensity_maybe = capex / revenue
    capex_intensity_maybe = apply_missing(rng, capex_intensity_maybe, 0.04)

    tickers = make_tickers(n)
    companies = [f"Company {i+1:04d}" for i in range(n)]

    df = pd.DataFrame({
        "company": companies,
        "ticker": tickers,
        "sector": sector_col,
        "industry": industry_col,
        "sbti_present": sbti_present,
        "revenue_latest": revenue,
        "market_cap": market_cap,
        "capex_latest": capex,
        "capex_intensity": capex_intensity_maybe,
    })

    df.to_csv(OUT_FILE, index=False)
    print(f"Saved synthetic dataset: {OUT_FILE} ({len(df)} rows)")

if __name__ == "__main__":
    main()
