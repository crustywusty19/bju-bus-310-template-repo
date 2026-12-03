-- 04_chicago_cancellations.sql
-- One row per Chicago trip that was completed or cancelled (in_progress excluded).
-- Used by: chisq.py (cancellation rate, airport vs. non-airport)
-- Expected: n = 4,643
--   airport:     1,768 trips, 237 cancelled (13.4%)
--   non-airport: 2,875 trips, 427 cancelled (14.9%)
SELECT
    t.trip_id,
    CASE WHEN lp.zone_type = 'airport' OR ld.zone_type = 'airport'
         THEN 1 ELSE 0 END AS airport,
    t.status,
    CASE WHEN t.status = 'cancelled' THEN 1 ELSE 0 END AS cancelled
FROM trips t
JOIN locations lp ON lp.location_id = t.pickup_location_id
JOIN locations ld ON ld.location_id = t.dropoff_location_id
WHERE lp.city = 'Chicago'
  AND t.status IN ('completed', 'cancelled');
