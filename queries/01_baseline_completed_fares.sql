-- 01_baseline_completed_fares.sql
-- Class baseline check: every completed trip in all four cities.
-- Expected (computed in Python): n = 16,827, mean total_fare = $35.93, SD = $26.44.
-- SQLite has no standard deviation function, so this returns rows and the
-- Python script computes n, mean and SD.
SELECT
    trip_id,
    total_fare
FROM trips
WHERE status = 'completed';
