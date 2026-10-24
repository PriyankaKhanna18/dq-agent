-- dq-agent check R18 | dimension=data_type | table=customers
WITH source AS (
  SELECT * FROM `customers`
),
filtered AS (
  SELECT * FROM source
),
flagged AS (
  SELECT filtered.*, (`kyc_review_date` IS NOT NULL AND SAFE_CAST(`kyc_review_date` AS DATE) IS NULL) AS dq_failed
  FROM filtered
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
