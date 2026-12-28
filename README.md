# Zepto SKU-Level Demand-Forecasting Model

## Run Order (Reproduces All Outputs)
1. `python generate_data.py`
2. `python clean_data.py`
3. `python run_sql.py sql/01_weekly_demand.sql data/weekly_demand.csv`
4. `python forecast.py`
5. `python run_sql.py sql/02_rank_forecast.sql outputs/top3_by_category.csv`
6. `python backtest.py`
7. `python run_sql.py sql/03_cold_start.sql outputs/cold_start_check.csv`

## A3. Data-Quality Log
| Rule | Affected Rows (from run) | Verification Check |
| :--- | :--- | :--- |
| Drop exact duplicates | 50 (30,374 -> 30,324) | Row count drops by 50 |
| Trim/uppercase `sku_id` | SKU formatting variants | Distinct `sku_id` drops 96 -> 33 |
| Parse `price_inr` | All rows | Integer cast with no errors |
| Blank `units_sold` > 1,000 | 12 | Max `units_sold` ≤ 1,000 |
| Keep remaining blanks | 254 total blanks | No zero-filling applied |

Blank `units_sold` is still needed to track missingness; a blank means unrecorded/invalid sales, and filling it with `0` would invent information.

## B3. Top 3 SKUs by Category (Paste SQL Output)
`<paste output of sql/02_rank_forecast.sql>`

## C2 & C3. Backtest Results (Paste Script Output)
`<paste C2 tables and C3 metrics from python backtest.py>`

## E2. Model Card
Forecasts weekly units and INR value for weeks 145–148 (6 Oct to 2 Nov 2025) across 30 qualifying SKUs (origin 144; synthetic history 2 Jan 2023 to 5 Oct 2025, 144 weeks). Method: (1) R2 non-festive baseline over weeks `W-12` to `W-1` (≥ 4 weeks); (2) R3 festive ratio `weekly_units / baseline`; (3) R4 mean `(category, festival_label)` multiplier up to origin; (4) R5 `baseline * multiplier` (or `1` if non-festive) times `price_inr`; (5) C3 relative-error band. Accuracy bounds: paste C2/C3 metrics above. Drift risks: (1) 4-week avg APE > 1.5× backtest APE -> re-fit; (2) shift in festive ratio variance -> audit multipliers; (3) rising missing-day share -> check ingestion. Limitations: synthetic data; only 2–3 past occurrences per festival; cold-start SKUs (`SKU031`–`SKU033`) have small non-festive samples (t-multiplier 12.71 vs 1.96 at `n = 2` makes intervals ~6.5× wider, so normal intervals are optimistic).

## Pasted Script Output
`<paste stdout from commands 1-7>`
