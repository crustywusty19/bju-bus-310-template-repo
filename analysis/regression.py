"""Regression (Branch 2): multiple linear regression on earnings per hour.

Model A: earnings_per_hour ~ airport + wait_mins + C(pickup_hour)
Model B: Model A + distance_km
  (assumes route distance is known at booking, since apps estimate it then)

Showing A next to B reveals the airport coefficient flipping sign once distance
is held constant.

Reads:  queries/03_chicago_completed_trips.sql
Writes: data/regression_coefficients.csv, data/regression_fit.csv,
        data/regression_residuals.csv, data/regression_diagnostics.csv,
        data/distance_bins.csv, data/overlap_check.csv

Same-distance check: airport trips run 15-43 km and city trips mostly under 18 km,
so they only share the 15-25 km range. Model B's single distance slope stretches
beyond that shared range. The check compares the two groups using only trips in
15-25 km, with no model, to see whether the direction and size hold up.

Curved-distance check (model "B_curve"): Model B assumes earnings rise with distance
along one straight line, and the distance bands show they don't (city earnings level
off). B_curve swaps the straight line for a flexible curve (a 5-part B-spline) and
reports how the airport estimate changes. Saved alongside A and B; it does not
replace them.

Also saved for the same 15-25 km trips: fare per km and minutes per km, which show
whether airport trips earn less per hour because they pay less per km or because
they are slower.
"""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.stattools import durbin_watson

from db import check, finish, run_query, save

trips = run_query("03_chicago_completed_trips.sql")
print(f"n = {len(trips):,} completed Chicago trips (no rows dropped)")

formulas = {
    "A": "earnings_per_hour ~ airport + wait_mins + C(pickup_hour)",
    "B": "earnings_per_hour ~ airport + wait_mins + C(pickup_hour) + distance_km",
}
models = {name: smf.ols(f, data=trips).fit() for name, f in formulas.items()}

coef_rows, fit_rows, diag_rows = [], [], []
for name, m in models.items():
    robust = m.get_robustcov_results(cov_type="HC3")  # check against unequal variance
    ci = m.conf_int()
    for i, term in enumerate(m.params.index):
        coef_rows.append({
            "model": name, "term": term, "coef": m.params[term], "std_err": m.bse[term],
            "t_stat": m.tvalues[term], "p_value": m.pvalues[term],
            "ci95_low": ci.loc[term, 0], "ci95_high": ci.loc[term, 1],
            "p_value_hc3": robust.pvalues[i],
        })
    fit_rows.append({"model": name, "formula": formulas[name], "n": int(m.nobs),
                     "r_squared": m.rsquared, "adj_r_squared": m.rsquared_adj,
                     "f_stat": m.fvalue, "f_p_value": m.f_pvalue,
                     "residual_se": np.sqrt(m.scale)})
    bp_lm, bp_p, _, _ = het_breuschpagan(m.resid, m.model.exog)
    # Independence: residuals in time order (2 = no pattern; below ~1.5 or above ~2.5 is a concern).
    dw = durbin_watson(m.resid.loc[trips.sort_values("requested_at").index])
    diag_rows.append({"model": name, "breusch_pagan_lm": bp_lm, "breusch_pagan_p": bp_p,
                      "durbin_watson_time_order": dw,
                      "residual_mean": m.resid.mean(), "residual_skew": m.resid.skew(),
                      "residual_kurtosis": m.resid.kurt(),
                      "max_abs_corr_airport_distance": abs(trips[["airport", "distance_km"]].corr().iloc[0, 1])})

    print(f"\n=== Model {name}: {formulas[name]}")
    print(f"  n = {int(m.nobs):,}, R2 = {m.rsquared:.3f}, adj. R2 = {m.rsquared_adj:.3f}")
    for term in ["Intercept", "airport", "wait_mins", "distance_km"]:
        if term in m.params:
            print(f"  {term:12s} {m.params[term]:+8.2f}  (SE {m.bse[term]:.2f}, "
                  f"p = {m.pvalues[term]:.3g}, HC3 p = {robust.pvalues[list(m.params.index).index(term)]:.3g})")
    print(f"  Breusch-Pagan p = {bp_p:.3g} (small p = residual spread is not constant)")
    print(f"  Durbin-Watson, residuals in time order = {dw:.2f} (about 2 = no time pattern)")

# Curved-distance check: same as Model B, but distance may bend instead of being one straight line.
CURVE = "earnings_per_hour ~ airport + wait_mins + C(pickup_hour) + bs(distance_km, df=5)"
mc = smf.ols(CURVE, data=trips).fit()
mc_robust = mc.get_robustcov_results(cov_type="HC3")
ci_c = mc.conf_int()
coef_rows.append({"model": "B_curve", "term": "airport", "coef": mc.params["airport"], "std_err": mc.bse["airport"],
                  "t_stat": mc.tvalues["airport"], "p_value": mc.pvalues["airport"],
                  "ci95_low": ci_c.loc["airport", 0], "ci95_high": ci_c.loc["airport", 1],
                  "p_value_hc3": mc_robust.pvalues[list(mc.params.index).index("airport")]})
fit_rows.append({"model": "B_curve", "formula": CURVE, "n": int(mc.nobs), "r_squared": mc.rsquared,
                 "adj_r_squared": mc.rsquared_adj, "f_stat": mc.fvalue, "f_p_value": mc.f_pvalue,
                 "residual_se": np.sqrt(mc.scale)})
print(f"\n=== Curved-distance check (B_curve): {CURVE}")
print(f"  airport {mc.params['airport']:+.2f} (95% CI {ci_c.loc['airport', 0]:+.2f} to {ci_c.loc['airport', 1]:+.2f}), "
      f"R2 = {mc.rsquared:.3f}")

coefs = pd.DataFrame(coef_rows)
save(coefs, "regression_coefficients.csv")
save(pd.DataFrame(fit_rows), "regression_fit.csv")
save(pd.DataFrame(diag_rows), "regression_diagnostics.csv")

# Trip-level rows for the dashboard: residual plots, plus distance and pickup hour so the
# dashboard can compare airport and city trips over any distance range or time of day.
resid = pd.DataFrame({"trip_id": trips.trip_id, "airport": trips.airport,
                      "distance_km": trips.distance_km, "pickup_hour": trips.pickup_hour,
                      "earnings_per_hour": trips.earnings_per_hour.round(3)})
for name, m in models.items():
    resid[f"fitted_{name}"] = m.fittedvalues.round(3)
    resid[f"resid_{name}"] = m.resid.round(3)
save(resid, "regression_residuals.csv")

# Why the flip: airport trips are far longer, and distance raises earnings/hour.
corr = trips[["airport", "distance_km"]].corr().iloc[0, 1]
print(f"\nCorrelation between airport flag and distance_km: {corr:.2f}")

# Same-distance check (no model) ------------------------------------------------
print("\nSame-distance check")
for seg, g in trips.groupby("airport"):
    print(f"  {'Airport' if seg else 'Non-airport'}: distance {g.distance_km.min():.1f} to "
          f"{g.distance_km.max():.1f} km (middle 90%: {g.distance_km.quantile(.05):.1f} to "
          f"{g.distance_km.quantile(.95):.1f})")
trips["segment"] = np.where(trips.airport == 1, "Airport", "Non-airport")
trips["distance_bin"] = (trips.distance_km // 5 * 5).astype(int)
bins = (trips.groupby(["distance_bin", "segment"])
        .agg(n=("trip_id", "size"), mean_earnings_per_hour=("earnings_per_hour", "mean"),
             mean_fare=("total_fare", "mean"), mean_distance_km=("distance_km", "mean"))
        .reset_index())
bins["bin_label"] = bins.distance_bin.astype(str) + "-" + (bins.distance_bin + 5).astype(str) + " km"
bins["bin_mid_km"] = bins.distance_bin + 2.5
bins["enough_trips"] = bins.n >= 30  # bins with fewer than 30 trips are too noisy to compare
print(bins.round(2).to_string(index=False))
save(bins, "distance_bins.csv")

LO, HI = 15, 25
ov = trips[(trips.distance_km >= LO) & (trips.distance_km < HI)]
ov_air, ov_non = ov[ov.airport == 1], ov[ov.airport == 0]
res = stats.ttest_ind(ov_air.earnings_per_hour, ov_non.earnings_per_hour, equal_var=False)
ci = res.confidence_interval(0.95)
overlap = pd.DataFrame([{
    "range_low_km": LO, "range_high_km": HI,
    "n_airport": len(ov_air), "n_non_airport": len(ov_non),
    "mean_distance_airport": ov_air.distance_km.mean(), "mean_distance_non_airport": ov_non.distance_km.mean(),
    "mean_eph_airport": ov_air.earnings_per_hour.mean(), "mean_eph_non_airport": ov_non.earnings_per_hour.mean(),
    "difference": ov_air.earnings_per_hour.mean() - ov_non.earnings_per_hour.mean(),
    "diff_ci95_low": ci.low, "diff_ci95_high": ci.high,
    "t_stat": res.statistic, "welch_df": res.df, "p_value": res.pvalue,
    # Why the gap: price per km vs. speed (minutes per km), averaged per trip.
    "fare_per_km_airport": (ov_air.total_fare / ov_air.distance_km).mean(),
    "fare_per_km_non_airport": (ov_non.total_fare / ov_non.distance_km).mean(),
    "min_per_km_airport": (ov_air.duration_mins / ov_air.distance_km).mean(),
    "min_per_km_non_airport": (ov_non.duration_mins / ov_non.distance_km).mean(),
}])
o = overlap.iloc[0]
print(f"  Trips {LO}-{HI} km: airport ${o.mean_eph_airport:.2f}/hr (n={len(ov_air)}, avg {o.mean_distance_airport:.1f} km) vs. "
      f"non-airport ${o.mean_eph_non_airport:.2f}/hr (n={len(ov_non)}, avg {o.mean_distance_non_airport:.1f} km)")
print(f"  Difference ${o.difference:.2f}/hr (95% CI ${ci.low:.2f} to ${ci.high:.2f}), Welch t = {res.statistic:.2f}, p = {res.pvalue:.3g}")
print(f"  Fare per km: airport ${o.fare_per_km_airport:.2f} vs. non-airport ${o.fare_per_km_non_airport:.2f}; "
      f"minutes per km: airport {o.min_per_km_airport:.2f} vs. non-airport {o.min_per_km_non_airport:.2f}")
save(overlap, "overlap_check.csv")

a, b = models["A"], models["B"]
print()
check("A n", a.nobs, 3979, 0)
check("A airport coef", a.params["airport"], 9.11, 0.005)
check("A airport p < 0.001", float(a.pvalues["airport"] < 0.001), 1, 0)
check("A wait_mins coef", a.params["wait_mins"], -2.41, 0.005)
check("A R2", a.rsquared, 0.36, 0.005)
check("B airport coef", b.params["airport"], -16.94, 0.005)
check("B airport p < 0.001", float(b.pvalues["airport"] < 0.001), 1, 0)
check("B distance_km coef", b.params["distance_km"], 1.47, 0.005)
check("B R2", b.rsquared, 0.43, 0.005)
finish()
