WITH sku_4w AS (
    SELECT
        f.sku_id,
        s.category,
        SUM(f.value_inr) AS value_4w_inr
    FROM forecast_next4w f
    INNER JOIN sku_master s
        ON f.sku_id = s.sku_id
    GROUP BY
        f.sku_id,
        s.category
),
ranked AS (
    SELECT
        category,
        sku_id,
        value_4w_inr,
        SUM(value_4w_inr) OVER (PARTITION BY category) AS category_total_inr,
        ROW_NUMBER() OVER (PARTITION BY category ORDER BY value_4w_inr DESC) AS rk
    FROM sku_4w
)
SELECT
    category,
    rk,
    sku_id,
    ROUND(value_4w_inr, 2) AS value_4w_inr,
    ROUND(100.0 * value_4w_inr / NULLIF(category_total_inr, 0), 2) AS share_pct
FROM ranked
WHERE rk <= 3
ORDER BY
    category,
    rk;
