"""Backtest R5 forecast at origins 94, 113, and 134 and compute accuracy bounds."""

import numpy as np
import pandas as pd
from forecast import load_inputs, make_forecast


def ape(actual, forecast):
    """Absolute percentage error, in percent."""
    return abs(actual - forecast) / actual * 100


def run_backtest(origins=(94, 113, 134)) -> pd.DataFrame:
    """Run backtest across origins and write outputs/backtest.csv (360 rows)."""
    weekly, sku, _ = load_inputs()
    cat_map = sku.set_index("sku_id")["category"]

    frames = []
    for origin in origins:
        fc = make_forecast(origin=origin, horizon=4)
        actuals = weekly[["sku_id", "week_no", "weekly_units", "is_festive_week"]].rename(
            columns={"weekly_units": "actual_units"}
        )
        merged = fc.merge(actuals, on=["sku_id", "week_no"], how="left")
        merged["origin"] = origin
        merged["category"] = merged["sku_id"].map(cat_map)
        merged["no_uplift_forecast"] = merged["baseline_units"]
        merged["model_ape"] = merged.apply(lambda r: ape(r["actual_units"], r["forecast_units"]), axis=1)
        merged["no_uplift_ape"] = merged.apply(lambda r: ape(r["actual_units"], r["no_uplift_forecast"]), axis=1)
        frames.append(merged)

    bt = pd.concat(frames, ignore_index=True)
    bt.to_csv("outputs/backtest.csv", index=False)

    # C2: Accuracy tables
    print("=== C2 Overall MAPE ===")
    print("Model MAPE:", round(bt["model_ape"].mean(), 2), "No-uplift MAPE:", round(bt["no_uplift_ape"].mean(), 2))

    print("=== C2 Festive vs Non-Festive MAPE ===")
    print(bt.groupby("is_festive_week")[["model_ape", "no_uplift_ape"]].mean().round(2))

    print("=== C2 MAPE by Category ===")
    print(bt.groupby("category")[["model_ape", "no_uplift_ape"]].mean().round(2))

    # C3: Relative error band
    e = (bt["actual_units"] - bt["forecast_units"]) / bt["forecast_units"]
    mu = float(e.mean())
    s = float(e.std(ddof=1))
    within_1s = float(((e >= mu - s) & (e <= mu + s)).mean() * 100)
    within_2s = float(((e >= mu - 2 * s) & (e <= mu + 2 * s)).mean() * 100)

    low_factor = 1.0 + mu - 1.96 * s
    high_factor = 1.0 + mu + 1.96 * s
    bt["lower_units"] = bt["forecast_units"] * low_factor
    bt["upper_units"] = bt["forecast_units"] * high_factor
    in_band = float(((bt["actual_units"] >= bt["lower_units"]) & (bt["actual_units"] <= bt["upper_units"])).mean() * 100)

    print("=== C3 Accuracy Band ===")
    print(f"mu={mu:.4f}, s={s:.4f}, within_1s={within_1s:.2f}%, within_2s={within_2s:.2f}%, in_band={in_band:.2f}%")

    # Attach band to outputs/forecast_next4w.csv
    fc_path = "outputs/forecast_next4w.csv"
    fc = pd.read_csv(fc_path)
    fc["lower_units"] = fc["forecast_units"] * low_factor
    fc["upper_units"] = fc["forecast_units"] * high_factor
    fc.to_csv(fc_path, index=False)
    return bt


if __name__ == "__main__":
    run_backtest()
