"""Festive-uplift demand forecasting (R2, R4, R5) and cold-start extension."""

import os
import numpy as np
import pandas as pd


def load_inputs(
    weekly_path: str = "data/weekly_demand.csv",
    sku_path: str = "data/sku_master.csv",
    calendar_path: str = "data/calendar.csv",
):
    """Load weekly demand, SKU master, and calendar tables."""
    weekly = pd.read_csv(weekly_path)
    sku = pd.read_csv(sku_path)
    cal = pd.read_csv(calendar_path)[["week_no", "week_start", "festival_label", "is_festive_week"]].drop_duplicates()
    return weekly, sku, cal


def baseline(weekly_df: pd.DataFrame, origin: int, min_weeks: int = 4) -> pd.DataFrame:
    """Compute R2 baseline for week origin + 1 using non-festive weeks in [origin-12, origin-1]."""
    target_week = origin + 1
    window = weekly_df[
        (weekly_df["week_no"] >= origin - 12)
        & (weekly_df["week_no"] <= origin - 1)
        & (weekly_df["is_festive_week"] == 0)
        & (weekly_df["weekly_units"].notna())
    ]
    agg = (
        window.groupby("sku_id", as_index=False)
        .agg(n_non_festive_weeks=("week_no", "nunique"), baseline_units=("weekly_units", "mean"))
    )
    qual = agg[agg["n_non_festive_weeks"] >= min_weeks].copy()
    qual["origin"] = origin
    qual["target_week"] = target_week
    return qual[["sku_id", "origin", "target_week", "n_non_festive_weeks", "baseline_units"]]


def festive_multipliers(origin: int, weekly_path: str = "data/weekly_demand.csv", sku_path: str = "data/sku_master.csv") -> pd.DataFrame:
    """Compute R4 multipliers by (category, festival_label) using only weeks <= origin."""
    weekly, sku, _ = load_inputs(weekly_path=weekly_path, sku_path=sku_path)
    hist = weekly[weekly["week_no"] <= origin].merge(sku[["sku_id", "category"]], on="sku_id", how="inner")

    # Identify qualifying SKUs at origin using R2 over weeks <= origin
    non_fest = hist[(hist["is_festive_week"] == 0) & (hist["weekly_units"].notna())]
    base_by_sku = (
        non_fest.groupby("sku_id", as_index=False)
        .agg(n_weeks=("week_no", "nunique"), sku_baseline=("weekly_units", "mean"))
    )
    qual_base = base_by_sku[base_by_sku["n_weeks"] >= 4]

    fest_rows = hist[
        (hist["is_festive_week"] == 1)
        & (hist["festival_label"].notna())
        & (hist["festival_label"] != "")
        & (hist["weekly_units"].notna())
    ].merge(qual_base[["sku_id", "sku_baseline"]], on="sku_id", how="inner")
    fest_rows["ratio"] = fest_rows["weekly_units"] / fest_rows["sku_baseline"]

    mults = (
        fest_rows.groupby(["category", "festival_label"], as_index=False)
        .agg(multiplier=("ratio", "mean"), n_obs=("ratio", "count"))
    )
    return mults


def make_forecast(
    origin: int,
    horizon: int = 4,
    weekly_path: str = "data/weekly_demand.csv",
    sku_path: str = "data/sku_master.csv",
    calendar_path: str = "data/calendar.csv",
) -> pd.DataFrame:
    """Generate R5 forecast for qualifying SKUs across weeks origin+1 .. origin+horizon."""
    weekly, sku, cal = load_inputs(weekly_path, sku_path, calendar_path)
    base_df = baseline(weekly, origin=origin, min_weeks=4).merge(
        sku[["sku_id", "category", "sku_name"]], on="sku_id", how="inner"
    )
    price_map = (
        weekly[weekly["week_no"] <= origin]
        .sort_values("week_no")
        .groupby("sku_id", as_index=False)["price_inr"]
        .last()
    )
    base_df = base_df.merge(price_map, on="sku_id", how="left")
    mults = festive_multipliers(origin, weekly_path=weekly_path, sku_path=sku_path)

    future_weeks = cal[(cal["week_no"] >= origin + 1) & (cal["week_no"] <= origin + horizon)].copy()
    future_weeks["festival_label"] = future_weeks["festival_label"].fillna("")

    rows = []
    for _, s in base_df.iterrows():
        for _, w in future_weeks.iterrows():
            label = w["festival_label"]
            if label:
                match = mults[(mults["category"] == s["category"]) & (mults["festival_label"] == label)]
                mult = float(match["multiplier"].iloc[0]) if len(match) else 1.0
            else:
                mult = 1.0
            forecast_units = float(s["baseline_units"]) * mult
            value_inr = forecast_units * float(s["price_inr"])
            rows.append({
                "sku_id": s["sku_id"],
                "week_no": int(w["week_no"]),
                "week_start": w["week_start"],
                "festival_label": label,
                "baseline_units": float(s["baseline_units"]),
                "multiplier": mult,
                "forecast_units": forecast_units,
                "price_inr": float(s["price_inr"]),
                "value_inr": value_inr,
            })
    return pd.DataFrame(rows)


def run_cold_start_extension(origin: int = 144) -> pd.DataFrame:
    """Build outputs/forecast_cold_start.csv (E3b), Navratri check (E3c), and intervals (E3d)."""
    weekly, sku, cal = load_inputs()
    cold_ids = ["SKU031", "SKU032", "SKU033"]
    mults = festive_multipliers(origin)
    future_weeks = cal[(cal["week_no"] >= origin + 1) & (cal["week_no"] <= origin + 4)].copy()
    future_weeks["festival_label"] = future_weeks["festival_label"].fillna("")

    price_map = weekly.sort_values("week_no").groupby("sku_id", as_index=False)["price_inr"].last().set_index("sku_id")["price_inr"]
    cat_map = sku.set_index("sku_id")["category"]

    out_rows = []
    print("=== E3(c) & E3(d) Cold-Start Diagnostics ===")
    for sid in cold_ids:
        sub = weekly[(weekly["sku_id"] == sid) & (weekly["week_no"].between(133, 144))]
        non_fest = sub[(sub["is_festive_week"] == 0) & (sub["weekly_units"].notna())]
        n_weeks = int(non_fest["week_no"].nunique())
        base_units = float(non_fest["weekly_units"].mean())
        sd_units = float(non_fest["weekly_units"].std(ddof=1)) if n_weeks > 1 else np.nan
        se_units = sd_units / np.sqrt(n_weeks) if n_weeks > 1 else np.nan
        ci_low = base_units - 1.96 * se_units if pd.notna(se_units) else np.nan
        ci_high = base_units + 1.96 * se_units if pd.notna(se_units) else np.nan
        print(f"{sid}: n_non_festive={n_weeks}, baseline={base_units:.2f}, sd={sd_units:.2f}, 95%_band=[{ci_low:.2f}, {ci_high:.2f}]")

        # E3(c) Navratri check on weeks 143 and 144
        nav_mult_rows = mults[(mults["category"] == cat_map[sid]) & (mults["festival_label"] == "Navratri")]
        nav_mult = float(nav_mult_rows["multiplier"].iloc[0]) if len(nav_mult_rows) else 1.0
        for w_check in [143, 144]:
            actual_row = sub[sub["week_no"] == w_check]
            if len(actual_row):
                actual_u = float(actual_row["weekly_units"].iloc[0])
                pred_u = base_units * nav_mult
                ape_val = abs(actual_u - pred_u) / actual_u * 100
                print(f"  Navratri check {sid} week {w_check}: actual={actual_u:.2f}, pred={pred_u:.2f}, APE={ape_val:.2f}%")

        # E3(b) Forecast weeks 145..148
        for _, w in future_weeks.iterrows():
            label = w["festival_label"]
            if label:
                m_rows = mults[(mults["category"] == cat_map[sid]) & (mults["festival_label"] == label)]
                mult = float(m_rows["multiplier"].iloc[0]) if len(m_rows) else 1.0
            else:
                mult = 1.0
            f_units = base_units * mult
            p_inr = float(price_map[sid])
            out_rows.append({
                "sku_id": sid,
                "week_no": int(w["week_no"]),
                "festival_label": label,
                "n_weeks": n_weeks,
                "baseline_units": base_units,
                "multiplier": mult,
                "forecast_units": f_units,
                "price_inr": p_inr,
                "value_inr": f_units * p_inr,
            })

    os.makedirs("outputs", exist_ok=True)
    cold_df = pd.DataFrame(out_rows)
    cold_df.to_csv("outputs/forecast_cold_start.csv", index=False)
    print("Cold-start INR total:", round(cold_df["value_inr"].sum(), 2))
    return cold_df


if __name__ == "__main__":
    os.makedirs("outputs", exist_ok=True)
    fc = make_forecast(origin=144)
    fc.to_csv("outputs/forecast_next4w.csv", index=False)

    weekly, sku, _ = load_inputs()
    qual_ids = set(baseline(weekly, origin=144)["sku_id"])
    all_ids = set(sku["sku_id"])
    cold_skus = sorted(all_ids - qual_ids)
    print("Cold-start SKUs excluded from forecast_next4w.csv:", cold_skus)

    weekly_summary = (
        fc.groupby(["week_no", "week_start", "festival_label"], as_index=False)
        .agg(total_units=("forecast_units", "sum"), total_value_inr=("value_inr", "sum"))
    )
    print(weekly_summary.to_string(index=False))
    run_cold_start_extension(origin=144)
