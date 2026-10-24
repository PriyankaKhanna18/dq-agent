-- dq-agent check R12 | dimension=reference_data | table=customers
WITH source AS (
  SELECT * FROM `customers`
),
filtered AS (
  SELECT * FROM source
),
flagged AS (
  SELECT filtered.*, (filtered.`nationality_code` IS NOT NULL AND dq_ref.dq_ref_key IS NULL) AS dq_failed
  FROM filtered
  LEFT JOIN (SELECT DISTINCT `country_code` AS dq_ref_key FROM `ref_countries` WHERE `country_code` IS NOT NULL) AS dq_ref
    ON filtered.`nationality_code` = dq_ref.dq_ref_key
)
SELECT
  COUNT(*) AS evaluated,
  COUNTIF(dq_failed) AS failing,
  (SELECT COUNT(*) FROM source) - COUNT(*) AS excluded_by_filter
FROM flagged
