-- dq-agent check R07 | dimension=range | table=accounts
WITH source AS (
  SELECT * FROM `accounts`
),
filtered AS (
  SELECT * FROM source
),
flagged AS (
  SELECT filtered.*, (`opening_date` IS NOT NULL AND (`opening_date` < CAST(@p_min AS DATE) OR `opening_date` > CAST(@p_max AS DATE))) AS dq_failed
  FROM filtered
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
