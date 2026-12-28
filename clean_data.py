"""Clean raw daily sales data according to Part A1 rules."""

import numpy as np
import pandas as pd


def log_state(step_name: str, df: pd.DataFrame) -> None:
    """Print row count and distinct sku_id count for auditability."""
    distinct_skus = df["sku_id"].nunique(dropna=True)
    print(f"{step_name}: rows={len(df)}, distinct_sku_id={distinct_skus}")


def clean_daily_sales(raw_path: str = "data/raw_daily_sales.csv", out_path: str = "data/clean_daily_sales.csv") -> pd.DataFrame:
    """Apply A1 cleaning rules in order and persist clean_daily_sales.csv."""
    df = pd.read_csv(raw_path)
    log_state("A1_before", df)

    # Rule 1: drop exact duplicate rows
    before_rows = len(df)
    df = df.drop_duplicates().copy()
    print(f"Rule 1 (drop exact duplicates): affected={before_rows - len(df)}")
    log_state("A1_after_rule1", df)

    # Rule 2: strip spaces from sku_id and uppercase
    before_sku = df["sku_id"].copy()
    df["sku_id"] = df["sku_id"].astype(str).str.strip().str.upper()
    sku_changed = int((before_sku != df["sku_id"]).sum())
    print(f"Rule 2 (normalize sku_id): affected={sku_changed}")
    log_state("A1_after_rule2", df)

    # Rule 3: parse selling_price text into integer price_inr
    cleaned_price = (
        df["selling_price"]
        .astype(str)
        .str.replace(r"(Rs\.?|₹|,|\s)", "", regex=True)
        .str.strip()
    )
    df["price_inr"] = pd.to_numeric(cleaned_price, errors="raise").astype(int)
    print(f"Rule 3 (parse price_inr): rows_parsed={len(df)}")
    log_state("A1_after_rule3", df)

    # Rule 4: units_sold > 1000 -> blank (NaN)
    df["units_sold"] = pd.to_numeric(df["units_sold"], errors="coerce")
    over_1000_mask = df["units_sold"] > 1000
    blanked_count = int(over_1000_mask.sum())
    df.loc[over_1000_mask, "units_sold"] = np.nan
    print(f"Rule 4 (blank units_sold > 1000): affected={blanked_count}")
    log_state("A1_after_rule4", df)

    # Rule 5: keep remaining blanks as NaN (do not impute 0)
    total_blanks = int(df["units_sold"].isna().sum())
    print(f"Rule 5 (preserve blanks): total_blank_units_sold={total_blanks}")

    clean_df = df[["sale_date", "sku_id", "units_sold", "price_inr"]].copy()
    clean_df.to_csv(out_path, index=False)
    return clean_df


if __name__ == "__main__":
    clean_daily_sales()
