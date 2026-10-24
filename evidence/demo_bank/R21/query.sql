-- dq-agent check R21 | dimension=pattern | table=customers
WITH source AS (
  SELECT * FROM `customers`
),
filtered AS (
  SELECT * FROM source
  WHERE `residence_country` = @f0
),
flagged AS (
  SELECT filtered.*, (`phone` IS NOT NULL AND NOT REGEXP_CONTAINS(`phone`, @p_regex)) AS dq_failed
  FROM filtered
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
