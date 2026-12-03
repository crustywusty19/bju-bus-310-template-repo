-- 05_surge_by_segment.sql
-- Surge comparison: airport vs. NON-airport (not vs. overall), completed Chicago trips.
-- Answers James's Checkpoint 2 feedback, point 2.
-- Expected: about 24% of trips have surge > 1 in BOTH segments.
SELECT
    CASE WHEN lp.zone_type = 'airport' OR ld.zone_type = 'airport'
         THEN 'Airport' ELSE 'Non-airport' END AS segment,
    COUNT(*)                                            AS n_trips,
    SUM(CASE WHEN t.surge_multiplier > 1 THEN 1 ELSE 0 END) AS n_surge,
    ROUND(AVG(CASE WHEN t.surge_multiplier > 1 THEN 1.0 ELSE 0 END), 4) AS share_surge,
    ROUND(AVG(t.surge_multiplier), 4)                   AS mean_surge_multiplier
FROM trips t
JOIN locations lp ON lp.location_id = t.pickup_location_id
JOIN locations ld ON ld.location_id = t.dropoff_location_id
WHERE lp.city = 'Chicago'
  AND t.status = 'completed'
GROUP BY segment
ORDER BY segment;
