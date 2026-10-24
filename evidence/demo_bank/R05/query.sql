-- dq-agent check R05 | dimension=range | table=transactions
WITH source AS (
  SELECT * FROM `transactions`
),
filtered AS (
  SELECT * FROM source
  WHERE `txn_type` IN UNNEST(@f0)
),
flagged AS (
  SELECT filtered.*, (`amount` IS NOT NULL AND (`amount` < CAST(@p_min AS FLOAT64) OR `amount` > CAST(@p_max AS FLOAT64))) AS dq_failed
  FROM filtered
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
