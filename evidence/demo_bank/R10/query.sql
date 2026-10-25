-- dq-agent check R10 | dimension=duplicate | table=customers
WITH source AS (
  SELECT * FROM `customers`
),
filtered AS (
  SELECT * FROM source
  WHERE `national_id` IS NOT NULL
),
flagged AS (
  SELECT filtered.*, (`national_id` IS NOT NULL AND ROW_NUMBER() OVER (PARTITION BY `national_id`) > 1) AS dq_failed
  FROM filtered
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
