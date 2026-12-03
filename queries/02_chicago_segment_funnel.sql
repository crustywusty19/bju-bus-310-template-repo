-- 02_chicago_segment_funnel.sql
-- Row counts at each filter step, so every drop is visible.
-- Step 1: all trips
-- Step 2: Chicago trips (pickup city; trips never cross cities)
-- Step 3: Chicago, excluding status = 'in_progress' (used by the chi-squared test)
-- Step 4: Chicago, status = 'completed' only (used for fares and the regression)
-- Each step is also split by the airport flag.
WITH chicago AS (
    SELECT
        t.status,
        CASE WHEN lp.zone_type = 'airport' OR ld.zone_type = 'airport'
             THEN 1 ELSE 0 END AS airport
    FROM trips t
    JOIN locations lp ON lp.location_id = t.pickup_location_id
    JOIN locations ld ON ld.location_id = t.dropoff_location_id
    WHERE lp.city = 'Chicago'
)
SELECT 1 AS step, 'All trips (all cities)' AS description,
       (SELECT COUNT(*) FROM trips) AS n,
       NULL AS n_airport, NULL AS n_non_airport
UNION ALL
SELECT 2, 'Chicago trips (any status)',
       COUNT(*), SUM(airport), SUM(1 - airport)
FROM chicago
UNION ALL
SELECT 3, 'Chicago, completed + cancelled (in_progress dropped)',
       COUNT(*), SUM(airport), SUM(1 - airport)
FROM chicago WHERE status IN ('completed', 'cancelled')
UNION ALL
SELECT 4, 'Chicago, completed only',
       COUNT(*), SUM(airport), SUM(1 - airport)
FROM chicago WHERE status = 'completed'
ORDER BY step;
