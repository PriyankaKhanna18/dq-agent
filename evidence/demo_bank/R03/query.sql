-- dq-agent check R03 | dimension=no_data | table=accounts
WITH source AS (
  SELECT * FROM `accounts`
),
filtered AS (
  SELECT * FROM source
),
flagged AS (
  SELECT filtered.*, (`currency` IS NULL OR TRIM(`currency`) = '') AS dq_failed
  FROM filtered
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
