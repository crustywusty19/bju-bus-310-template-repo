-- 03_chicago_completed_trips.sql
-- One row per completed Chicago trip, with the airport flag and derived variables.
-- Used by: descriptives.py, ttest.py, regression.py
-- Expected: n = 3,979 (1,531 airport, 2,448 non-airport).
--
-- Definitions:
--   airport           = 1 if pickup OR dropoff zone_type = 'airport' (O'Hare, Midway), else 0
--   wait_mins         = started_at - requested_at, in minutes (rider wait for pickup,
--                       NOT airport queue time)
--   pickup_hour       = hour (0-23) of requested_at; treated as categorical in the regression
--   earnings_per_hour = total_fare / ((wait_mins + duration_mins) / 60)
--                       (total_fare is what the rider pays, not driver take-home)
SELECT
    t.trip_id,
    t.driver_id,
    t.rider_id,
    lp.zone_name AS pickup_zone,
    ld.zone_name AS dropoff_zone,
    CASE WHEN lp.zone_type = 'airport' OR ld.zone_type = 'airport'
         THEN 1 ELSE 0 END AS airport,
    t.requested_at,
    CAST(strftime('%H', t.requested_at) AS INTEGER) AS pickup_hour,
    (strftime('%s', t.started_at) - strftime('%s', t.requested_at)) / 60.0 AS wait_mins,
    t.duration_mins,
    t.distance_km,
    t.base_fare,
    t.surge_multiplier,
    t.total_fare,
    t.total_fare
        / (((strftime('%s', t.started_at) - strftime('%s', t.requested_at)) / 60.0
            + t.duration_mins) / 60.0) AS earnings_per_hour
FROM trips t
JOIN locations lp ON lp.location_id = t.pickup_location_id
JOIN locations ld ON ld.location_id = t.dropoff_location_id
WHERE lp.city = 'Chicago'
  AND t.status = 'completed';
