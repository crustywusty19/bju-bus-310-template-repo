"""BUS 310 final project dashboard: airport vs. city trips in Chicago.

Reads ONLY the result CSVs in data/ (written by the scripts in analysis/).
It never opens rideshare.db.
"""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "data"

# Validated categorical palette, slots 1-2 (blue / orange): color-blind safe pair.
SEGMENTS = ["Airport", "Non-airport"]
COLORS = ["#257de0", "#f47230"]
SEG_SCALE = alt.Scale(domain=SEGMENTS, range=COLORS)


@st.cache_data
def load(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / name)


def fmt_p(p: float) -> str:
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


def source(query: str, script: str, csv: str) -> None:
    st.caption(f"Source: `queries/{query}` → `analysis/{script}` → `data/{csv}`")


funnel = load("segment_funnel.csv")
desc = load("descriptives.csv").set_index("segment")
ci = load("fare_ci.csv").set_index("segment")
surge = load("surge_by_segment.csv").set_index("segment")
tt = load("ttest_results.csv").set_index("outcome")
chi_tab = load("chisq_table.csv").set_index("segment")
chi = load("chisq_results.csv").iloc[0]
coefs = load("regression_coefficients.csv")
fit = load("regression_fit.csv").set_index("model")
diag = load("regression_diagnostics.csv").set_index("model")
resid = load("regression_residuals.csv")
riders = load("rider_repeats.csv").iloc[0]

A, N = desc.loc["Airport"], desc.loc["Non-airport"]
coef = coefs.set_index(["model", "term"])
air_A, air_B = coef.loc[("A", "airport")], coef.loc[("B", "airport")]
dist_B = coef.loc[("B", "distance_km")]

st.set_page_config(page_title="Airport vs. City Trips | BUS 310", layout="centered")

# 1. Question and decision ---------------------------------------------------
st.title("Should we steer Chicago drivers toward the airport?")
st.markdown("BUS 310 Final Project · Justin Lee · RideShare data, Jan 2022 – Jun 2024")
st.markdown(
    "**Question:** Do airport trips earn drivers enough more per ride than regular city "
    "trips to justify steering more drivers toward airport zones?\n\n"
    "**Decision:** Should the company use bonuses, surge pricing or app prompts to steer "
    "drivers toward airport zones, or keep them in the city?"
)
st.info(
    f"**Short answer: no airport-only bonus.** Airport trips pay more per hour "
    f"(${A.mean_earnings_per_hour:.2f} vs. ${N.mean_earnings_per_hour:.2f}) only because they are "
    f"much longer. At the same distance, an airport trip earns about "
    f"**${abs(air_B.coef):.2f}/hour less**. If the goal is driver earnings, reward long trips instead."
)

# 2. Segment definition and n -------------------------------------------------
st.header("1. Who is in the analysis")
st.markdown(
    "**Chicago trips only**, so price differences between cities don't muddy the comparison. "
    "A trip is an **airport trip** if its pickup **or** dropoff is O'Hare or Midway "
    "(`zone_type = 'airport'`). Every other Chicago trip is **non-airport**."
)
c1, c2, c3 = st.columns(3)
c1.metric("Completed Chicago trips", f"{int(A.n + N.n):,}")
c2.metric("Airport", f"{int(A.n):,}")
c3.metric("Non-airport", f"{int(N.n):,}")
with st.expander("How many rows each filter keeps and drops"):
    f = funnel.rename(columns={"description": "Filter step", "n": "Trips", "n_airport": "Airport",
                               "n_non_airport": "Non-airport", "dropped_from_previous": "Dropped"})
    for col in ["Trips", "Airport", "Non-airport", "Dropped"]:
        f[col] = f[col].map(lambda v: "—" if pd.isna(v) else f"{int(v):,}")
    st.dataframe(f.drop(columns="step"), hide_index=True, width="stretch")
    st.caption("Fares and the regression use completed trips. The cancellation test uses "
               "completed + cancelled. Trips still in progress are excluded everywhere.")
source("02_chicago_segment_funnel.sql", "descriptives.py", "segment_funnel.csv")

# 3. Descriptive table and charts --------------------------------------------
st.header("2. What the trips look like")
table = pd.DataFrame({
    "Airport": [f"{int(A.n):,}", f"${A.mean_fare:.2f}", f"${A.median_fare:.2f}", f"${A.sd_fare:.2f}",
                f"{A.mean_distance_km:.2f} km", f"{A.mean_duration_mins:.2f} min",
                f"{A.mean_wait_mins:.2f} min", f"${A.mean_earnings_per_hour:.2f}",
                f"{surge.loc['Airport', 'share_surge']:.1%}"],
    "Non-airport": [f"{int(N.n):,}", f"${N.mean_fare:.2f}", f"${N.median_fare:.2f}", f"${N.sd_fare:.2f}",
                    f"{N.mean_distance_km:.2f} km", f"{N.mean_duration_mins:.2f} min",
                    f"{N.mean_wait_mins:.2f} min", f"${N.mean_earnings_per_hour:.2f}",
                    f"{surge.loc['Non-airport', 'share_surge']:.1%}"],
}, index=["Trips (n)", "Mean fare", "Median fare", "SD of fare", "Mean distance", "Mean trip time",
          "Mean rider wait for pickup", "Mean earnings per hour", "Share of trips with surge > 1"])
st.table(table)
st.caption(
    f"95% confidence interval for the mean airport fare: ${ci.loc['Airport', 'ci95_low']:.2f} to "
    f"${ci.loc['Airport', 'ci95_high']:.2f} (t-interval, df = {int(ci.loc['Airport', 'df']):,}). "
    "Surge is the same in both segments (about 24%), so surge pricing does not explain the fare gap."
)


def seg_bar(col: str, title: str) -> alt.Chart:
    d = desc.reset_index()[["segment", col]]
    base = alt.Chart(d, title=title).encode(
        x=alt.X("segment:N", title=None, sort=SEGMENTS, axis=alt.Axis(labelAngle=0)),
        y=alt.Y(f"{col}:Q", title="US dollars", axis=alt.Axis(format="$,.0f", grid=True)),
    )
    bars = base.mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=56).encode(
        color=alt.Color("segment:N", scale=SEG_SCALE, legend=None),
        tooltip=[alt.Tooltip("segment:N", title="Segment"),
                 alt.Tooltip(f"{col}:Q", title=title, format="$,.2f")],
    )
    labels = base.mark_text(dy=-8, fontSize=13).encode(text=alt.Text(f"{col}:Q", format="$,.2f"))
    return (bars + labels).properties(height=260)


b1, b2 = st.columns(2)
b1.altair_chart(seg_bar("mean_fare", "Mean fare per trip"), width="stretch")
b2.altair_chart(seg_bar("mean_earnings_per_hour", "Mean earnings per hour"), width="stretch")
st.markdown(
    f"Airport trips cost **{A.mean_fare / N.mean_fare:.1f}×** as much per ride, but they are also "
    f"**{A.mean_distance_km / N.mean_distance_km:.1f}×** as long. Per hour, the gap shrinks to "
    f"about ${A.mean_earnings_per_hour - N.mean_earnings_per_hour:.2f}."
)
st.caption("Earnings per hour = total fare ÷ ((rider wait + trip time) ÷ 60). "
           "The fare is what the rider pays, not driver take-home pay.")
source("03_chicago_completed_trips.sql, 05_surge_by_segment.sql", "descriptives.py",
       "descriptives.csv, fare_ci.csv, surge_by_segment.csv")

# 4. T-test -------------------------------------------------------------------
st.header("3. Is the difference real? (Welch t-test)")
fare_t, eph_t = tt.loc["Fare ($)"], tt.loc["Earnings per hour ($)"]
st.markdown(
    f"- **Fare:** airport trips cost **${fare_t.difference:.2f} more** on average "
    f"(95% CI ${fare_t.diff_ci95_low:.2f} to ${fare_t.diff_ci95_high:.2f}; "
    f"t = {fare_t.t_stat:.1f}, p {fmt_p(fare_t.p_value)}).\n"
    f"- **Earnings per hour:** airport trips earn **${eph_t.difference:.2f} more per hour** on average "
    f"(95% CI ${eph_t.diff_ci95_low:.2f} to ${eph_t.diff_ci95_high:.2f}; "
    f"t = {eph_t.t_stat:.1f}, p {fmt_p(eph_t.p_value)})."
)
st.markdown(
    "**In plain English:** if airport and city trips really paid the same on average, a gap this big "
    "would almost never show up by chance. Both differences are real. But the t-test does not ask "
    "*why* airport trips pay more. The regression in section 5 does."
)
st.caption("Welch's version is used because the two groups have very different spreads "
           f"(SD ${A.sd_fare:.2f} vs. ${N.sd_fare:.2f}) and sizes, so a pooled t-test would be wrong.")
source("03_chicago_completed_trips.sql", "ttest.py", "ttest_results.csv")

# 5. Chi-squared --------------------------------------------------------------
st.header("4. Do airport trips cancel more? (chi-squared test)")
k1, k2, k3 = st.columns(3)
k1.metric("Airport cancel rate", f"{chi_tab.loc['Airport', 'cancel_rate']:.1%}",
          help=f"{int(chi_tab.loc['Airport', 'cancelled'])} of {int(chi_tab.loc['Airport', 'total']):,}")
k2.metric("Non-airport cancel rate", f"{chi_tab.loc['Non-airport', 'cancel_rate']:.1%}",
          help=f"{int(chi_tab.loc['Non-airport', 'cancelled'])} of {int(chi_tab.loc['Non-airport', 'total']):,}")
k3.metric("p-value", f"{chi.p_value:.2f}")
st.markdown(
    f"Airport: {int(chi_tab.loc['Airport', 'cancelled'])} of {int(chi_tab.loc['Airport', 'total']):,} "
    f"trips cancelled. Non-airport: {int(chi_tab.loc['Non-airport', 'cancelled'])} of "
    f"{int(chi_tab.loc['Non-airport', 'total']):,}. χ² = {chi.chi2:.2f}, df = {int(chi.dof)}, "
    f"p = {chi.p_value:.2f}.\n\n"
    "**Not significant.** There is no evidence that airport trips cancel at a different rate, so "
    "cancellations are not a reason for or against steering drivers to the airport."
)
st.caption(f"Uses Yates' continuity correction (scipy's default for a 2×2 table). Without it, "
           f"χ² = {chi.chi2_no_correction:.2f}, p = {chi.p_value_no_correction:.2f}: same conclusion.")
source("04_chicago_cancellations.sql", "chisq.py", "chisq_table.csv, chisq_results.csv")

# 6. Regression A vs. B ---------------------------------------------------------
st.header("5. The key finding: the airport premium flips")
st.markdown(
    "Two regressions predict **earnings per hour**. Both control for rider wait time and the hour "
    "of the request. Model B also controls for **trip distance**."
)

rows = {"airport": "Airport trip (vs. city)", "wait_mins": "Rider wait (per minute)",
        "distance_km": "Distance (per km)", "Intercept": "Intercept"}
reg = []
for term, label in rows.items():
    r = {"Term": label}
    for m in ["A", "B"]:
        if (m, term) in coef.index:
            c = coef.loc[(m, term)]
            r[f"Model {m}"] = f"{c.coef:+.2f}  (p {fmt_p(c.p_value)})"
        else:
            r[f"Model {m}"] = "not in model"
    reg.append(r)
reg.append({"Term": "Pickup hour (23 dummies)", "Model A": "included", "Model B": "included"})
reg.append({"Term": "R²", "Model A": f"{fit.loc['A', 'r_squared']:.3f}",
            "Model B": f"{fit.loc['B', 'r_squared']:.3f}"})
reg.append({"Term": "n", "Model A": f"{int(fit.loc['A', 'n']):,}", "Model B": f"{int(fit.loc['B', 'n']):,}"})
st.table(pd.DataFrame(reg).set_index("Term"))

flip = pd.DataFrame({
    "model": ["Model A (no distance)", "Model B (+ distance)"],
    "coef": [air_A.coef, air_B.coef],
    "low": [air_A.ci95_low, air_B.ci95_low],
    "high": [air_A.ci95_high, air_B.ci95_high],
})
fbase = alt.Chart(flip, title="Airport effect on earnings per hour, with 95% CI").encode(
    y=alt.Y("model:N", title=None, sort=None, axis=alt.Axis(labelLimit=220, labelFontSize=13)),
)
fchart = (
    alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#888888", strokeDash=[4, 4]).encode(x="x:Q")
    + fbase.mark_rule(strokeWidth=2, color="#257de0").encode(
        x=alt.X("low:Q", title="US dollars per hour (0 = no difference)", axis=alt.Axis(format="$,.0f")),
        x2="high:Q")
    + fbase.mark_circle(size=140, color="#257de0", opacity=1).encode(
        x="coef:Q",
        tooltip=[alt.Tooltip("model:N", title="Model"),
                 alt.Tooltip("coef:Q", title="Airport effect", format="$,.2f"),
                 alt.Tooltip("low:Q", title="95% CI low", format="$,.2f"),
                 alt.Tooltip("high:Q", title="95% CI high", format="$,.2f")])
    + fbase.mark_text(dy=-16, fontSize=13).encode(x="coef:Q", text=alt.Text("coef:Q", format="+$,.2f"))
).properties(height=190)
st.altair_chart(fchart, width="stretch")

st.warning(
    f"**Why it flips.** Airport trips are the long trips (average {A.mean_distance_km:.1f} km vs. "
    f"{N.mean_distance_km:.1f} km), and every extra km adds about ${dist_B.coef:.2f}/hour. "
    f"Model A credits that distance effect to \"airport\" (+${air_A.coef:.2f}/hr). "
    f"Once Model B compares trips **of the same distance**, an airport trip earns "
    f"**${abs(air_B.coef):.2f}/hour less**, probably because of airport traffic and slow "
    "pickup/dropoff areas."
)
st.caption(
    "Model B assumes trip distance is known before the trip. That's reasonable because apps estimate "
    "the route distance at booking, so a distance-based incentive could be offered up front."
)
with st.expander("Regression assumptions and residuals"):
    st.markdown(
        f"- **Residual spread is not constant** (Breusch-Pagan p {fmt_p(diag.loc['B', 'breusch_pagan_p'])}), "
        "which is common with earnings data. Re-running with HC3 robust standard errors keeps every key "
        f"coefficient at p < 0.001 (airport in Model B: HC3 p {fmt_p(air_B.p_value_hc3)}).\n"
        f"- Residuals are right-skewed (skew {diag.loc['B', 'residual_skew']:.2f}): some trips earn far "
        "more than predicted. These are mostly surge-priced trips, and surge isn't in the model because "
        "it hits both segments equally (about 24%). With n = 3,979, the coefficient estimates are still reliable.\n"
        "- Airport and distance are strongly related (r = 0.85). That is the reason for the flip, and "
        "it widens the airport standard error, but the coefficient is still clearly significant."
    )
    sample = resid.assign(segment=resid.airport.map({1: "Airport", 0: "Non-airport"}))
    rchart = alt.Chart(sample, title="Model B: residuals vs. fitted values").mark_circle(
        size=14, opacity=0.35).encode(
        x=alt.X("fitted_B:Q", title="Predicted earnings per hour ($)", scale=alt.Scale(zero=False)),
        y=alt.Y("resid_B:Q", title="Residual ($/hr)"),
        color=alt.Color("segment:N", scale=SEG_SCALE, legend=alt.Legend(title=None, orient="top")),
        tooltip=[alt.Tooltip("segment:N", title="Segment"),
                 alt.Tooltip("fitted_B:Q", title="Predicted", format="$,.2f"),
                 alt.Tooltip("resid_B:Q", title="Residual", format="$,.2f"),
                 alt.Tooltip("distance_km:Q", title="Distance (km)", format=".1f")],
    ).properties(height=360)
    st.altair_chart(rchart, width="stretch")
source("03_chicago_completed_trips.sql", "regression.py",
       "regression_coefficients.csv, regression_fit.csv, regression_diagnostics.csv, regression_residuals.csv")

# 7. Recommendation ------------------------------------------------------------
st.header("6. Recommendation")
st.success(
    "**Don't pay airport-zone bonuses or add airport-only steering prompts.** The airport premium "
    "comes from trip length, not from the airport itself. Mile for mile, airport trips earn drivers less.\n\n"
    "**If the goal is driver earnings, reward long trips instead,** using the route distance the app "
    "already estimates at booking. This targets what actually raises earnings per hour."
)
st.markdown(
    "**How we'd know it worked:** pilot a long-trip incentive in part of Chicago and compare earnings "
    "per hour, acceptance of long trips and cancellation rates against the rest of the city before "
    "rolling it out."
)

# 8. Limitations ---------------------------------------------------------------
st.header("7. Limitations")
st.markdown(
    "- **No airport queue time.** Drivers often wait in an airport lot before a pickup. The data "
    "doesn't record that, so real airport earnings per hour are probably *even lower* than shown.\n"
    "- **`total_fare` isn't driver take-home pay.** There's no commission or driver-pay column; "
    "this analysis assumes driver pay moves with the fare.\n"
    "- **The data ends in June 2024**, so newer pricing or traffic patterns aren't reflected.\n"
    f"- **Some riders take many trips** ({int(riders.n_trips):,} trips came from {int(riders.n_riders):,} "
    f"riders, up to {int(riders.max_trips_per_rider)} each), so trips aren't fully "
    "independent of each other.\n"
    "- **Distance-at-booking assumption:** Model B treats trip distance as known in advance. Apps "
    "estimate it at booking, but the actual route can differ.\n"
    "- **One city:** results are for Chicago and may not hold in other cities."
)
st.divider()
st.caption("Every number on this page comes from a saved SQL query and Python script in the project "
           "repository. See README.md to re-run everything.")
