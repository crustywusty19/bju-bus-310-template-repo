"""Hypothesis test (Branch 1): Welch two-sample t-tests, airport vs. non-airport.

H0: mean(airport) = mean(non-airport);  H1: the means differ (two-sided).
Welch's version is used because the two groups have very different SDs
($23.48 vs. $11.97 for fare) and sizes, so the equal-variance (pooled) test
is not appropriate.

Reads:  queries/03_chicago_completed_trips.sql
Writes: data/ttest_results.csv
"""
import numpy as np
import pandas as pd
from scipy import stats

from db import check, finish, run_query, save

trips = run_query("03_chicago_completed_trips.sql")
air = trips[trips.airport == 1]
non = trips[trips.airport == 0]
print(f"n = {len(trips):,} completed Chicago trips (airport {len(air):,}, non-airport {len(non):,})")

rows = []
for col, label in [("total_fare", "Fare ($)"), ("earnings_per_hour", "Earnings per hour ($)")]:
    x, y = air[col], non[col]
    res = stats.ttest_ind(x, y, equal_var=False)
    ci = res.confidence_interval(0.95)  # CI for mean(airport) - mean(non-airport)
    rows.append({
        "outcome": label,
        "n_airport": len(x), "n_non_airport": len(y),
        "mean_airport": x.mean(), "mean_non_airport": y.mean(),
        "sd_airport": x.std(ddof=1), "sd_non_airport": y.std(ddof=1),
        "difference": x.mean() - y.mean(),
        "diff_ci95_low": ci.low, "diff_ci95_high": ci.high,
        "t_stat": res.statistic, "welch_df": res.df, "p_value": res.pvalue,
        "skew_airport": x.skew(), "skew_non_airport": y.skew(),
    })
    print(f"\n{label}: airport ${x.mean():.2f} vs. non-airport ${y.mean():.2f} "
          f"(difference ${x.mean() - y.mean():.2f}, 95% CI ${ci.low:.2f} to ${ci.high:.2f})")
    print(f"  Welch t = {res.statistic:.2f}, df = {res.df:.1f}, p = {res.pvalue:.3g}"
          + ("  (below the smallest number a computer can store; report as p < 0.001)" if res.pvalue == 0 else ""))

out = pd.DataFrame(rows)
save(out, "ttest_results.csv")

r = out.set_index("outcome")
print()
check("fare t-stat", r.loc["Fare ($)", "t_stat"], 50.6, 0.05)
check("fare p < 0.001", float(r.loc["Fare ($)", "p_value"] < 0.001), 1, 0)
check("earnings/hr t-stat", r.loc["Earnings per hour ($)", "t_stat"], 9.5, 0.05)
check("earnings/hr p < 0.001", float(r.loc["Earnings per hour ($)", "p_value"] < 0.001), 1, 0)
finish()
