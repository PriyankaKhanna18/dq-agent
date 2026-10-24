-- dq-agent check R22 | dimension=pattern | table=accounts
WITH source AS (
  SELECT * FROM `accounts`
),
filtered AS (
  SELECT * FROM source
),
flagged AS (
  SELECT filtered.*, (`account_id` IS NOT NULL AND NOT REGEXP_CONTAINS(`account_id`, @p_regex)) AS dq_failed
  FROM filtered
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
