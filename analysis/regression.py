"""Regression (Branch 2): multiple linear regression on earnings per hour.

Model A: earnings_per_hour ~ airport + wait_mins + C(pickup_hour)
Model B: Model A + distance_km
  (assumes route distance is known at booking, since apps estimate it then)

Showing A next to B reveals the airport coefficient flipping sign once distance
is held constant.

Reads:  queries/03_chicago_completed_trips.sql
Writes: data/regression_coefficients.csv, data/regression_fit.csv,
        data/regression_residuals.csv, data/regression_diagnostics.csv
"""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.stats.diagnostic import het_breuschpagan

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
    diag_rows.append({"model": name, "breusch_pagan_lm": bp_lm, "breusch_pagan_p": bp_p,
                      "residual_mean": m.resid.mean(), "residual_skew": m.resid.skew(),
                      "residual_kurtosis": m.resid.kurt()})

    print(f"\n=== Model {name}: {formulas[name]}")
    print(f"  n = {int(m.nobs):,}, R2 = {m.rsquared:.3f}, adj. R2 = {m.rsquared_adj:.3f}")
    for term in ["Intercept", "airport", "wait_mins", "distance_km"]:
        if term in m.params:
            print(f"  {term:12s} {m.params[term]:+8.2f}  (SE {m.bse[term]:.2f}, "
                  f"p = {m.pvalues[term]:.3g}, HC3 p = {robust.pvalues[list(m.params.index).index(term)]:.3g})")
    print(f"  Breusch-Pagan p = {bp_p:.3g} (small p = residual spread is not constant)")

coefs = pd.DataFrame(coef_rows)
save(coefs, "regression_coefficients.csv")
save(pd.DataFrame(fit_rows), "regression_fit.csv")
save(pd.DataFrame(diag_rows), "regression_diagnostics.csv")

# Fitted values and residuals for a residual plot in the dashboard.
resid = pd.DataFrame({"trip_id": trips.trip_id, "airport": trips.airport,
                      "distance_km": trips.distance_km})
for name, m in models.items():
    resid[f"fitted_{name}"] = m.fittedvalues.round(3)
    resid[f"resid_{name}"] = m.resid.round(3)
save(resid, "regression_residuals.csv")

# Why the flip: airport trips are far longer, and distance raises earnings/hour.
corr = trips[["airport", "distance_km"]].corr().iloc[0, 1]
print(f"\nCorrelation between airport flag and distance_km: {corr:.2f}")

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
