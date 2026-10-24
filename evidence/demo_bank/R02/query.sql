-- dq-agent check R02 | dimension=no_data | table=customers
WITH source AS (
  SELECT * FROM `customers`
),
filtered AS (
  SELECT * FROM source
),
flagged AS (
  SELECT filtered.*, (`date_of_birth` IS NULL) AS dq_failed
  FROM filtered
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
