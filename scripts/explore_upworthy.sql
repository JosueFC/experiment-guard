-- Day 11: exploration of the Upworthy exploratory split.
-- Run from the repository root, after scripts/download_upworthy.py:
--   duckdb -c ".read scripts/explore_upworthy.sql"

CREATE OR REPLACE VIEW pkg AS
SELECT * FROM read_csv('data/raw/upworthy-archive-exploratory-packages-03.12.2020.csv');

DESCRIBE pkg;

-- Number of rows and of distinct tests.
SELECT COUNT(*) AS number_of_rows,
       COUNT(DISTINCT clickability_test_id) AS number_of_tests
FROM pkg;

-- Earliest and latest created_at.
SELECT MIN(created_at) AS earliest,
       MAX(created_at) AS latest
FROM pkg;

-- Nulls in the four key columns.
SELECT COUNT(*) - COUNT(clickability_test_id) AS nulls_test_id,
       COUNT(*) - COUNT(created_at) AS nulls_created_at,
       COUNT(*) - COUNT(impressions) AS nulls_impressions,
       COUNT(*) - COUNT(clicks) AS nulls_clicks
FROM pkg;

-- Rows with more clicks than impressions (expect 0).
SELECT COUNT(*) AS rows_clicks_above_impressions
FROM pkg
WHERE clicks > impressions;

-- The file has no problem column (it predates the June 2024 report), so derive
-- it: created from 2013-06-25 through 2014-01-10 inclusive.
CREATE OR REPLACE VIEW flagged AS
SELECT
    *,
    created_at >= TIMESTAMP '2013-06-25 00:00:00'
        AND created_at < TIMESTAMP '2014-01-11 00:00:00' AS problem
FROM pkg;

SELECT problem, COUNT(*) AS n_rows, MIN(created_at), MAX(created_at)
FROM flagged
GROUP BY problem
ORDER BY problem;

-- Flagged and mixed tests.
WITH per_test AS (
    SELECT
        clickability_test_id,
        bool_or(problem) AS any_flagged,
        bool_and(problem) AS all_flagged
    FROM flagged
    GROUP BY clickability_test_id
)
SELECT
    COUNT(*) AS total_tests,
    COUNT(*) FILTER (WHERE any_flagged) AS flagged_tests,
    COUNT(*) FILTER (WHERE any_flagged)::DOUBLE / COUNT(*) AS flagged_share,
    COUNT(*) FILTER (WHERE any_flagged AND NOT all_flagged) AS mixed_tests
FROM per_test;

-- Arms per test, by flag.
WITH test_arms AS (
    SELECT
        clickability_test_id,
        bool_or(problem) AS problem,
        COUNT(*) AS n_arms
    FROM flagged
    GROUP BY clickability_test_id
)
SELECT
    problem,
    n_arms,
    COUNT(*) AS n_tests
FROM test_arms
GROUP BY problem, n_arms
ORDER BY problem, n_arms;

-- Impressions per row, by flag.
SELECT
    problem,
    COUNT(*) AS n_rows,
    MIN(impressions) AS min_impressions,
    median(impressions) AS median_impressions,
    MAX(impressions) AS max_impressions
FROM flagged
GROUP BY problem
ORDER BY problem;
