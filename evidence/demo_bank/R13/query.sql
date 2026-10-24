-- dq-agent check R13 | dimension=reference_data | table=accounts
WITH source AS (
  SELECT * FROM `accounts`
),
filtered AS (
  SELECT * FROM source
),
flagged AS (
  SELECT filtered.*, (`currency` IS NOT NULL AND `currency` NOT IN UNNEST(@p_allowed)) AS dq_failed
  FROM filtered
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
