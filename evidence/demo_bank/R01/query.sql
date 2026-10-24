-- dq-agent check R01 | dimension=no_data | table=customers
WITH source AS (
  SELECT * FROM `customers`
),
filtered AS (
  SELECT * FROM source
),
flagged AS (
  SELECT filtered.*, (`full_name_en` IS NULL OR TRIM(`full_name_en`) = '') AS dq_failed
  FROM filtered
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
