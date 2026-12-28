SELECT
    s.sku_id,
    s.sku_name,
    s.category,
    s.launch_date,
    COALESCE(w.non_festive_weeks, 0) AS non_festive_weeks_133_144
FROM sku_master s
LEFT JOIN (
    SELECT
        sku_id,
        COUNT(DISTINCT week_no) AS non_festive_weeks
    FROM weekly_demand
    WHERE week_no BETWEEN 133 AND 144
      AND is_festive_week = 0
      AND weekly_units IS NOT NULL
    GROUP BY sku_id
) w
    ON s.sku_id = w.sku_id
WHERE COALESCE(w.non_festive_weeks, 0) < 4
ORDER BY s.sku_id;
