-- dq-agent check R08 | dimension=range | table=customers
WITH source AS (
  SELECT * FROM `customers`
),
filtered AS (
  SELECT * FROM source
),
flagged AS (
  SELECT filtered.*, (`risk_score` IS NOT NULL AND (`risk_score` < CAST(@p_min AS FLOAT64) OR `risk_score` > CAST(@p_max AS FLOAT64))) AS dq_failed
  FROM filtered
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
