-- dq-agent check R06 | dimension=range | table=customers
WITH source AS (
  SELECT * FROM `customers`
),
filtered AS (
  SELECT * FROM source
),
flagged AS (
  SELECT filtered.*, (`onboarding_date` IS NOT NULL AND (`onboarding_date` < CAST(@p_min AS DATE) OR `onboarding_date` > CAST(@p_max AS DATE))) AS dq_failed
  FROM filtered
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
