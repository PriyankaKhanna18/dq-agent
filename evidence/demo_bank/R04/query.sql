-- dq-agent check R04 | dimension=no_data | table=transactions
WITH source AS (
  SELECT * FROM `transactions`
),
filtered AS (
  SELECT * FROM source
),
flagged AS (
  SELECT filtered.*, (`amount` IS NULL) AS dq_failed
  FROM filtered
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
