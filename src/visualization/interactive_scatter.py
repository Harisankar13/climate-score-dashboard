from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_FILE = PROJECT_ROOT / "data" / "processed" / "final_dataset.csv"
OUT_DIR = PROJECT_ROOT / "output"
OUT_DIR.mkdir(exist_ok=True)

def main():
    df = pd.read_csv(DATA_FILE)

    # Plotly cannot use NaN in marker size
    df["capex_size"] = df["capex_latest"].fillna(0)

    # For log axes, we need positive values and non-missing x/y
    df_plot = df.dropna(subset=["revenue_latest", "market_cap"]).copy()
    df_plot = df_plot[(df_plot["revenue_latest"] > 0) & (df_plot["market_cap"] > 0)]

    df_plot["SBTi Status"] = df_plot["sbti_present"].map({1: "Has SBTi target", 0: "No SBTi target"})
    df_plot["sector"] = df_plot["sector"].fillna("Unknown")

    fig = px.scatter(
        df_plot,
        x="revenue_latest",
        y="market_cap",
        color="SBTi Status",
        size="capex_size",
        hover_name="company",
        hover_data={
            "ticker": True,
            "sector": True,
            "industry": True,
            "capex_intensity": ":.3f",
            "revenue_latest": ":,.0f",
            "market_cap": ":,.0f",
            "capex_latest": ":,.0f",
        },
        facet_col="sector",
        facet_col_wrap=3,
        log_x=True,
        log_y=True,
        title="Fortune Companies: Size, Investment & SBTi Adoption",
        height=900,
    )

    fig.update_layout(
        legend_title_text="",
        margin=dict(l=40, r=40, t=80, b=40),
    )

    out_html = OUT_DIR / "sbti_interactive_scatter.html"
    fig.write_html(out_html)
    print(f"Saved interactive visualization to: {out_html}")

if __name__ == "__main__":
    main()
