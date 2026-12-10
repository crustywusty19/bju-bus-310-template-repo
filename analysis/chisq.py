"""Third component: chi-squared test of independence, cancellation vs. airport segment.

H0: cancellation rate is the same for airport and non-airport Chicago trips.
Uses completed + cancelled trips (in_progress excluded, since their outcome is unknown).

Reads:  queries/04_chicago_cancellations.sql
Writes: data/chisq_table.csv, data/chisq_results.csv
"""
import pandas as pd
from scipy import stats

from db import check, finish, run_query, save

df = run_query("04_chicago_cancellations.sql")
print(f"n = {len(df):,} Chicago trips, completed + cancelled")

df["segment"] = df.airport.map({1: "Airport", 0: "Non-airport"})
table = pd.crosstab(df.segment, df.status)[["cancelled", "completed"]]
print("\nObserved counts:")
print(table.to_string())

# scipy applies Yates' continuity correction by default for a 2x2 table.
chi2, p, dof, expected = stats.chi2_contingency(table.values, correction=True)
chi2_raw, p_raw, _, _ = stats.chi2_contingency(table.values, correction=False)

summary = table.reset_index()
summary["total"] = summary.cancelled + summary.completed
summary["cancel_rate"] = summary.cancelled / summary.total
summary["expected_cancelled"] = expected[:, 0]
print("\n" + summary.round(4).to_string(index=False))
save(summary, "chisq_table.csv")

results = pd.DataFrame([{
    "chi2": chi2, "dof": dof, "p_value": p, "yates_correction": True,
    "chi2_no_correction": chi2_raw, "p_value_no_correction": p_raw,
    "n": int(summary.total.sum()),
    "min_expected_count": float(expected.min()),  # assumption check: every cell should be >= 5
}])
save(results, "chisq_results.csv")
print(f"\nSmallest expected count: {expected.min():.1f} (needs to be at least 5)")
print(f"Chi-squared (Yates-corrected) = {chi2:.2f}, df = {dof}, p = {p:.3f}")
print(f"Chi-squared (no correction)   = {chi2_raw:.2f}, p = {p_raw:.3f}")
print("Not significant at 0.05: no evidence that cancellation rates differ." if p >= 0.05
      else "Significant at 0.05.")

s = summary.set_index("segment")
print()
check("airport cancelled", s.loc["Airport", "cancelled"], 237, 0)
check("airport total", s.loc["Airport", "total"], 1768, 0)
check("non-airport cancelled", s.loc["Non-airport", "cancelled"], 427, 0)
check("non-airport total", s.loc["Non-airport", "total"], 2875, 0)
check("airport cancel rate", s.loc["Airport", "cancel_rate"], 0.134, 0.0005)
check("non-airport cancel rate", s.loc["Non-airport", "cancel_rate"], 0.149, 0.0005)
check("chi-squared", chi2, 1.75, 0.005)
check("p-value", p, 0.19, 0.005)
finish()
