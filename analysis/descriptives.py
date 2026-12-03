"""Descriptive statistics: baseline check, segment funnel, airport vs. non-airport table,
95% CI for the mean airport fare, the surge comparison and repeat riders.

Reads:  queries/01, 02, 03, 05
Writes: data/segment_funnel.csv, data/descriptives.csv, data/fare_ci.csv,
        data/surge_by_segment.csv, data/rider_repeats.csv
"""
import numpy as np
import pandas as pd
from scipy import stats

from db import check, finish, run_query, save

# 1. Class baseline -----------------------------------------------------------
print("1. Class baseline (all cities, completed)")
base = run_query("01_baseline_completed_fares.sql")
print(f"  n = {len(base):,}")
check("baseline n", len(base), 16827, 0)
check("baseline mean fare", base.total_fare.mean(), 35.93, 0.005)
check("baseline SD fare", base.total_fare.std(ddof=1), 26.44, 0.005)

# 2. Segment funnel: n and rows dropped at each filter -----------------------
print("\n2. Segment funnel")
funnel = run_query("02_chicago_segment_funnel.sql")
funnel["dropped_from_previous"] = (funnel.n.shift() - funnel.n).astype("Int64")
print(funnel.to_string(index=False))
save(funnel, "segment_funnel.csv")

# 3. Descriptive table --------------------------------------------------------
print("\n3. Descriptive table, completed Chicago trips")
trips = run_query("03_chicago_completed_trips.sql")
print(f"  n = {len(trips):,} (no rows dropped: query 03 is already the final filter)")
trips["segment"] = np.where(trips.airport == 1, "Airport", "Non-airport")
trips["surged"] = (trips.surge_multiplier > 1).astype(int)

g = trips.groupby("segment")
desc = pd.DataFrame({
    "n": g.size(),
    "mean_fare": g.total_fare.mean(),
    "median_fare": g.total_fare.median(),
    "sd_fare": g.total_fare.std(ddof=1),
    "mean_distance_km": g.distance_km.mean(),
    "mean_duration_mins": g.duration_mins.mean(),
    "mean_wait_mins": g.wait_mins.mean(),
    "mean_earnings_per_hour": g.earnings_per_hour.mean(),
    "median_earnings_per_hour": g.earnings_per_hour.median(),
    "sd_earnings_per_hour": g.earnings_per_hour.std(ddof=1),
    "share_surge": g.surged.mean(),
}).reset_index()
print(desc.round(2).T.to_string(header=False))
save(desc, "descriptives.csv")

a, n = desc.set_index("segment").loc["Airport"], desc.set_index("segment").loc["Non-airport"]
targets = [  # (label, column, airport target, non-airport target, tolerance)
    ("n", "n", 1531, 2448, 0),
    ("mean fare", "mean_fare", 49.43, 16.68, 0.005),
    ("median fare", "median_fare", 41.56, 13.11, 0.005),
    ("SD fare", "sd_fare", 23.48, 11.97, 0.005),
    ("mean distance", "mean_distance_km", 25.14, 7.41, 0.005),
    ("mean duration", "mean_duration_mins", 44.88, 13.41, 0.005),
    ("mean earnings/hr", "mean_earnings_per_hour", 59.94, 50.63, 0.005),
    ("share surge > 1", "share_surge", 0.24, 0.24, 0.005),
]
for label, col, ta, tn, tol in targets:
    check(f"airport {label}", a[col], ta, tol)
    check(f"non-airport {label}", n[col], tn, tol)

# 4. 95% t-interval for the mean airport fare (Checkpoint 2) -----------------
print("\n4. 95% confidence interval for mean fare (t-interval)")
rows = []
for seg, grp in g:
    x = grp.total_fare
    m, se, df = x.mean(), stats.sem(x), len(x) - 1
    lo, hi = stats.t.interval(0.95, df, loc=m, scale=se)
    rows.append({"segment": seg, "n": len(x), "mean_fare": m, "se": se, "df": df,
                 "ci95_low": lo, "ci95_high": hi})
    print(f"  {seg}: mean ${m:.2f}, 95% CI ${lo:.2f} to ${hi:.2f} (df = {df})")
ci = pd.DataFrame(rows)
save(ci, "fare_ci.csv")
air_ci = ci.set_index("segment").loc["Airport"]
check("airport CI low", air_ci.ci95_low, 48.25, 0.005)
check("airport CI high", air_ci.ci95_high, 50.61, 0.005)

# 5. Surge comparison: airport vs. NON-airport (James's feedback) -------------
print("\n5. Surge share, airport vs. non-airport")
surge = run_query("05_surge_by_segment.sql")
print(surge.to_string(index=False))
save(surge, "surge_by_segment.csv")

# 6. Repeat riders (limitation: trips are not fully independent) -------------
print("\n6. Repeat riders, completed Chicago trips")
riders = pd.DataFrame([{
    "n_trips": len(trips),
    "n_riders": trips.rider_id.nunique(),
    "mean_trips_per_rider": len(trips) / trips.rider_id.nunique(),
    "max_trips_per_rider": int(trips.rider_id.value_counts().max()),
}])
print(riders.round(2).to_string(index=False))
save(riders, "rider_repeats.csv")

print()
finish()
