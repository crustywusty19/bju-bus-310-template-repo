"""BUS 310 final project dashboard: airport vs. city trips in Chicago.

Reads ONLY the result CSVs in data/ (written by the scripts in analysis/).
It never opens rideshare.db.

The whole dashboard is one custom component (dashboard/dashboard.js and .css) so it can be
interactive and animated. This file formats every tested number and writes every sentence.
The component draws, and its explorer recomputes means for the distance range and time of day
the viewer picks, from the trip-level rows in data/regression_residuals.csv.
"""
import json
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v2 as components

HERE = Path(__file__).parent
DATA = HERE / "data"
BG = "#081A33"         # deep Chicago navy (page background; the component has its own tokens)

st.set_page_config(page_title="Airport vs. City Trips | BUS 310", layout="wide")


@st.cache_data
def _read(name: str, modified: float) -> pd.DataFrame:
    return pd.read_csv(DATA / name)


def load(name: str) -> pd.DataFrame:
    # The file's modified time is part of the cache key, so re-running an analysis script
    # (or deploying new CSVs) is picked up without restarting the app.
    return _read(name, (DATA / name).stat().st_mtime)


def fmt_p(p: float) -> str:
    return "< 0.001" if p < 0.001 else f"= {p:.2f}"


def money(x: float, signed: bool = False) -> str:
    s = f"${abs(x):,.2f}"
    if signed:
        return ("+" if x >= 0 else "−") + s
    return ("−" if x < 0 else "") + s


def count(value: float, text: str, dec: int = 2, pre: str = "", suf: str = "") -> str:
    """A number that counts up on load. `text` is the final value, so it reads correctly anyway."""
    return (f'<span class="num" data-count="{abs(value)}" data-dec="{dec}" data-pre="{pre}" '
            f'data-suf="{suf}">{text}</span>')


def src(query: str, script: str, csv: str) -> str:
    return (f'<p class="src">From <code>queries/{query}</code> via <code>analysis/{script}</code> '
            f'to <code>data/{csv}</code></p>')


def table(header: list[str], rows: list[list[str]], right: set[int] = frozenset()) -> str:
    th = "".join(f'<th class="{"r" if i in right else ""}">{h}</th>' for i, h in enumerate(header))
    body = "".join("<tr>" + "".join(f'<td class="{"r" if i in right else ""}">{c}</td>' for i, c in enumerate(r))
                   + "</tr>" for r in rows)
    return f'<table class="t"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


def mini(air: float, city: float, air_txt: str, city_txt: str) -> str:
    """Airport-vs-city bar pair for a KPI tile, zero-based and scaled to the larger value."""
    top = max(air, city)
    row = lambda name, cls, v, txt: (
        f'<div class="mr"><span>{name}</span><div class="mt"><div class="mb {cls}" style="--w:{v / top * 62:.1f}%"></div>'
        f'<span class="mv" style="--w:{v / top * 62:.1f}%">{txt}</span></div></div>')
    return f'<div class="mini">{row("Airport", "air", air, air_txt)}{row("City", "city", city, city_txt)}</div>'


# ---------------------------------------------------------------------------
# Data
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
trips = load("regression_residuals.csv")
riders = load("rider_repeats.csv").iloc[0]
ov = load("overlap_check.csv").iloc[0]

A, N = desc.loc["Airport"], desc.loc["Non-airport"]
coef = coefs.set_index(["model", "term"])
air_A, air_B = coef.loc[("A", "airport")], coef.loc[("B", "airport")]
air_C = coef.loc[("B_curve", "airport")]   # Model B with a curved distance term
dist_B, wait_A = coef.loc[("B", "distance_km")], coef.loc[("A", "wait_mins")]
fare_t, eph_t = tt.loc["Fare ($)"], tt.loc["Earnings per hour ($)"]
# Headline gap: the direct 15-25 km comparison (no model) and its 95% CI.
gap, gap_lo, gap_hi = abs(ov.difference), abs(ov.diff_ci95_high), abs(ov.diff_ci95_low)
longer = A.mean_distance_km / N.mean_distance_km
ca, cn = chi_tab.loc["Airport"], chi_tab.loc["Non-airport"]
n_trips = int(A.n + N.n)

# ---------------------------------------------------------------------------
# Page shell: font, dark background, no Streamlit chrome.
st.html(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..900&display=swap');
html, body, .stApp {{ background: {BG}; }}
.block-container {{ max-width: 1440px; padding: 1.6rem 1.6rem 3rem; }}
header[data-testid="stHeader"] {{ background: transparent; }}
</style>
""")

# ---------------------------------------------------------------------------
# Content written here; drawn and animated by the component.
HOUR_GROUPS = [("All day", list(range(24))), ("Overnight", list(range(0, 6))), ("Morning", list(range(6, 12))),
               ("Afternoon", list(range(12, 18))), ("Evening", list(range(18, 24)))]
hour_titles = ["Every pickup hour", "Pickups 12 am to 5:59 am", "Pickups 6 am to 11:59 am",
               "Pickups 12 pm to 5:59 pm", "Pickups 6 pm to 11:59 pm"]
hour_buttons = "".join(
    f'<button type="button" role="tab" title="{t}" aria-selected="{"true" if i == 0 else "false"}">{g[0]}</button>'
    for i, (g, t) in enumerate(zip(HOUR_GROUPS, hour_titles)))

MODELS = [
    ("Without distance", air_A, f"Model A, p {fmt_p(air_A.p_value)}, R² {fit.loc['A', 'r_squared']:.2f}, "
     f"n = {int(fit.loc['A', 'n']):,}",
     "Controls for rider wait and hour of day only. Airport trips look like they pay more."),
    ("With distance", air_C, f"Model B with a curved distance term, p {fmt_p(air_C.p_value)}, "
     f"R² {fit.loc['B_curve', 'r_squared']:.2f}, n = {int(fit.loc['B_curve', 'n']):,}",
     "Adds trip distance. Compared at the same distance, airport trips earn less per hour."),
]
models = [{"label": lab, "v": m.coef, "lo": m.ci95_low, "hi": m.ci95_high, "detail": det, "note": note}
          for lab, m, det, note in MODELS]
models.append({"label": "Direct check", "v": ov.difference, "lo": ov.diff_ci95_low, "hi": ov.diff_ci95_high,
               "detail": f"15–25 km trips only, Welch t-test, p {fmt_p(ov.p_value)}, n = {int(ov.n_airport):,} "
                         f"vs. {int(ov.n_non_airport):,}",
               "note": "No model: only trips 15–25 km long, where both kinds exist. A smaller gap, same direction."})
model_buttons = "".join(
    f'<button type="button" role="tab" aria-selected="{"true" if i == 0 else "false"}">{m["label"]}</button>'
    for i, m in enumerate(models))

METRICS = [
    ("Fare", A.mean_fare, N.mean_fare, 2, "$", "", "$", f"Airport trips cost riders {money(A.mean_fare - N.mean_fare)} more"),
    ("Distance", A.mean_distance_km, N.mean_distance_km, 1, "", " km", "km", f"Airport trips go {longer:.1f}× as far"),
    ("Time", A.mean_duration_mins, N.mean_duration_mins, 1, "", " min", "min",
     f"Airport trips take {A.mean_duration_mins / N.mean_duration_mins:.1f}× as long"),
    ("Per hour", A.mean_earnings_per_hour, N.mean_earnings_per_hour, 2, "$", "", "$",
     f"Per hour of work the gap shrinks to {money(A.mean_earnings_per_hour - N.mean_earnings_per_hour)}"),
]
metric_buttons = "".join(
    f'<button type="button" role="tab" aria-selected="{"true" if i == 0 else "false"}">{m[0]}</button>'
    for i, m in enumerate(METRICS))

# Statistics tabs ------------------------------------------------------------
tests_pane = f"""
<div class="tstat">
  <div><span class="k">Fare, airport minus city</span><span class="v">{money(fare_t.difference, True)}</span>
    <span class="d">95% CI {money(fare_t.diff_ci95_low)} to {money(fare_t.diff_ci95_high)}. Welch t = {fare_t.t_stat:.1f},
    df = {fare_t.welch_df:,.0f}, p {fmt_p(fare_t.p_value)}</span></div>
  <div><span class="k">Earnings per hour, airport minus city</span><span class="v">{money(eph_t.difference, True)}/hr</span>
    <span class="d">95% CI {money(eph_t.diff_ci95_low)} to {money(eph_t.diff_ci95_high)}. Welch t = {eph_t.t_stat:.1f},
    df = {eph_t.welch_df:,.0f}, p {fmt_p(eph_t.p_value)}</span></div>
  <div><span class="k">Cancellations, airport vs. city</span><span class="v">{ca.cancel_rate:.1%} vs. {cn.cancel_rate:.1%}</span>
    <span class="d">χ² = {chi.chi2:.2f}, df = {int(chi.dof)}, p = {chi.p_value:.2f}, n = {int(chi.n):,}. Not significant.</span></div>
</div>
<p><b>What the t-tests show:</b> both gaps are far too big to be chance, so airport trips really do pay more per ride
and per hour. They show <i>that</i>, not <i>why</i>; the explorer and the regression show why (distance).</p>
<p><b>Why Welch's t-test:</b> the groups have very different spreads (fare SD {money(A.sd_fare)} vs. {money(N.sd_fare)})
and sizes ({int(A.n):,} vs. {int(N.n):,}). A pooled t-test assumes equal spreads.</p>
<p><b>Cancellations:</b> airport {int(ca.cancelled)} of {int(ca.total):,} trips, city {int(cn.cancelled)} of {int(cn.total):,}.
Yates' continuity correction is used (scipy's default for a 2×2 table); without it χ² = {chi.chi2_no_correction:.2f},
p = {chi.p_value_no_correction:.2f}, the same conclusion. Cancellations are not a reason for or against airport bonuses.</p>
{src("03_chicago_completed_trips.sql and 04_chicago_cancellations.sql", "ttest.py and chisq.py",
     "ttest_results.csv and chisq_results.csv")}
"""

reg_rows = []
for label, term in [("Airport trip (vs. city)", "airport"), ("Rider wait, per minute", "wait_mins"),
                    ("Distance, per km", "distance_km"), ("Intercept", "Intercept")]:
    row = [label]
    for m in ["A", "B"]:
        if (m, term) in coef.index:
            c = coef.loc[(m, term)]
            row.append(f"{money(c.coef, True)} <span style='color:var(--faint)'>(p {fmt_p(c.p_value)})</span>")
        else:
            row.append("<span style='color:var(--faint)'>not in model</span>")
    reg_rows.append(row)
reg_rows += [["Hour of day (23 categories)", "included", "included"],
             ["R²", f"{fit.loc['A', 'r_squared']:.2f}", f"{fit.loc['B', 'r_squared']:.2f}"],
             ["Trips (n)", f"{int(fit.loc['A', 'n']):,}", f"{int(fit.loc['B', 'n']):,}"]]
reg_pane = f"""
{table(["Earnings per hour, in dollars", "Model A: without distance", "Model B: with distance"], reg_rows, {1, 2})}
<p><b>How to read it:</b> holding wait and hour of day constant, each extra km goes with about {money(dist_B.coef)} more
per hour, and each extra minute of rider wait with about {money(abs(wait_A.coef))} less. Adding distance flips the
airport coefficient from {money(air_A.coef, True)} to {money(air_B.coef, True)} (95% CI {money(air_B.ci95_low)} to
{money(air_B.ci95_high)}). Model B explains {fit.loc['B', 'r_squared']:.0%} of the variation in earnings per hour; the
rest comes from things the data doesn't record, like traffic.</p>
<p><b>Why the headline says about {money(gap)}, not {money(abs(air_B.coef))}:</b> Model B assumes earnings rise with
distance along one straight line, and they don't (city earnings level off after about 5 km; see the assumption checks).
Letting distance follow a curve instead gives {money(air_C.coef, True)}/hr (95% CI {money(air_C.ci95_low)} to
{money(air_C.ci95_high)}, R² {fit.loc['B_curve', 'r_squared']:.2f}), so the straight line overstates the gap. The
headline uses the simplest check, with no model at all: airport and city trips only overlap at 15–25 km, and comparing
just those trips gives {money(ov.difference)}/hr (airport {money(ov.mean_eph_airport)}, n = {int(ov.n_airport):,}; city
{money(ov.mean_eph_non_airport)}, n = {int(ov.n_non_airport):,}; 95% CI {money(ov.diff_ci95_low)} to
{money(ov.diff_ci95_high)}, p {fmt_p(ov.p_value)}). Every version points the same way: at the same distance, airport
trips earn less per hour.</p>
<p><b>Why they earn less:</b> in the 15–25 km range airport trips actually charge a little more per km
({money(ov.fare_per_km_airport)} vs. {money(ov.fare_per_km_non_airport)}), but they are slower
({ov.min_per_km_airport:.2f} vs. {ov.min_per_km_non_airport:.2f} minutes per km), so each hour earns less.</p>
{src("03_chicago_completed_trips.sql", "regression.py", "regression_coefficients.csv, regression_fit.csv, overlap_check.csv")}
"""

checks = [
    ("Clean data", "No missing, duplicate or impossible values",
     "Counted blanks; checked min and max; compared trip time with timestamps",
     "Nothing missing; rider waits 2–12 min; trip times match timestamps. No rows removed."),
    ("t-tests", "Trips are independent; averages behave normally",
     f"Fare skew {fare_t.skew_airport:.1f} (airport) and {fare_t.skew_non_airport:.1f} (city)",
     f"Fares are right-skewed, but with {int(A.n):,} and {int(N.n):,} trips the averages are reliable."),
    ("Chi-squared", "Each trip in one cell; expected counts at least 5", "Looked at the expected-count table",
     f"Smallest expected count is {chi.min_expected_count:.0f}, far above 5."),
    ("Regression: straight line", "Earnings rise with distance at one steady rate",
     "Compared averages by distance band (the explorer)",
     "Not fully: city earnings level off after about 5 km while airport earnings keep climbing. With a curved "
     f"distance term the airport estimate is {money(air_C.coef, True)} instead of {money(air_B.coef, True)}, so the "
     "headline uses the direct same-distance check."),
    ("Regression: even spread", "Residuals spread about the same everywhere", "Breusch-Pagan test; residual plot below",
     f"Spread widens for higher predictions (p {fmt_p(diag.loc['B', 'breusch_pagan_p'])}). Re-ran with HC3 robust "
     f"errors: airport still p {fmt_p(air_B.p_value_hc3)}."),
    ("Regression: bell-shaped residuals", "Residuals roughly bell-shaped", "Histogram below",
     f"Right-skewed (skew {diag.loc['B', 'residual_skew']:.1f}), driven by surge-priced trips. With "
     f"{int(fit.loc['B', 'n']):,} trips the coefficients are still reliable."),
    ("Regression: independence", "Residuals don't follow a pattern over time", "Durbin-Watson test, trips in time order",
     f"{diag.loc['B', 'durbin_watson_time_order']:.2f} (2 means no pattern). Repeat riders remain a limit."),
    ("Regression: distinct predictors", "Predictors aren't near-copies of each other",
     "Correlation between the airport flag and distance",
     f"High (r = {diag.loc['B', 'max_abs_corr_airport_distance']:.2f}). It causes the flip and widens the airport "
     "estimate's uncertainty, which is why the direct check matters."),
]
assume_pane = f"""
{table(["Method", "Assumes", "How we checked", "Result"], [[f"<b>{a}</b>", b, c, d] for a, b, c, d in checks])}
<div class="resplots">
  <div><h3>Residuals vs. predictions</h3><p class="sub">Model B. Spread widens to the right.</p><div id="resid-scatter" class="chart"></div></div>
  <div><h3>Residual histogram</h3><p class="sub">Model B. Long right tail from surge-priced trips.</p><div id="resid-hist" class="chart"></div></div>
</div>
{src("03_chicago_completed_trips.sql", "regression.py", "regression_diagnostics.csv and regression_residuals.csv")}
"""

funnel_rows = [[r.description, f"{int(r.n):,}",
                "" if pd.isna(r.n_airport) else f"{int(r.n_airport):,}",
                "" if pd.isna(r.n_non_airport) else f"{int(r.n_non_airport):,}",
                "" if pd.isna(r.dropped_from_previous) else f"{int(r.dropped_from_previous):,}"]
               for r in funnel.itertuples()]
desc_rows = [
    ["Mean fare", money(A.mean_fare), money(N.mean_fare)],
    ["Median fare", money(A.median_fare), money(N.median_fare)],
    ["SD of fare", money(A.sd_fare), money(N.sd_fare)],
    ["95% CI for the mean fare", f"{money(ci.loc['Airport', 'ci95_low'])} to {money(ci.loc['Airport', 'ci95_high'])}",
     f"{money(ci.loc['Non-airport', 'ci95_low'])} to {money(ci.loc['Non-airport', 'ci95_high'])}"],
    ["Mean distance", f"{A.mean_distance_km:.2f} km", f"{N.mean_distance_km:.2f} km"],
    ["Mean trip time", f"{A.mean_duration_mins:.2f} min", f"{N.mean_duration_mins:.2f} min"],
    ["Mean rider wait for pickup", f"{A.mean_wait_mins:.2f} min", f"{N.mean_wait_mins:.2f} min"],
    ["Mean earnings per hour", money(A.mean_earnings_per_hour), money(N.mean_earnings_per_hour)],
    ["Share of trips with surge pricing", f"{surge.loc['Airport', 'share_surge']:.1%}", f"{surge.loc['Non-airport', 'share_surge']:.1%}"],
]
data_pane = f"""
<p><b>Segment:</b> Chicago trips only, so price differences between cities don't blur the comparison. A trip is an
<b>airport trip</b> if it starts or ends at O'Hare or Midway; every other Chicago trip is a <b>city trip</b>.
<b>Earnings per hour</b> = fare ÷ (rider wait + trip time).</p>
{table(["Filter step", "Trips", "Airport", "City", "Dropped"], funnel_rows, {1, 2, 3, 4})}
<p>Fares and the regression use completed trips; the cancellation test uses completed and cancelled trips. Trips still in
progress are left out. No values were missing, so no other rows were removed.</p>
{table(["", "Airport", "City"], desc_rows, {1, 2})}
{src("02_chicago_segment_funnel.sql, 03_chicago_completed_trips.sql and 05_surge_by_segment.sql", "descriptives.py",
     "segment_funnel.csv, descriptives.csv, fare_ci.csv and surge_by_segment.csv")}
"""

next_pane = f"""
<ol class="ladder">
  <li><b>Skip airport bonuses</b><span>They'd pay drivers to take trips that earn less per hour than city trips of the
  same length.</span></li>
  <li><b>Pilot a long-trip incentive</b><span>The driver-incentives team runs it in part of Chicago for one month.</span></li>
  <li><b>Measure, then decide</b><span>Compare earnings per hour, long-trip acceptance and cancellations with the rest of
  the city. The pilot is what would show cause; this data shows a relationship.</span></li>
</ol>
<ul class="limits">
  <li><b>Airport queue time</b> isn't recorded. Drivers often wait in an airport lot, so real airport earnings per hour
  are probably even lower than shown.</li>
  <li><b>Driver take-home pay:</b> <code>total_fare</code> is what the rider pays; there's no commission column. We
  assume driver pay moves with the fare.</li>
  <li><b>Why airport trips are slower</b> ({ov.min_per_km_airport:.2f} vs. {ov.min_per_km_non_airport:.2f} minutes per
  km at 15–25 km, even though they charge more per km) can't be shown. Traffic or slow airport pickup areas are
  guesses; GPS data would tell.</li>
  <li><b>Other explanations:</b> day of the week and O'Hare vs. Midway aren't in the model. Both would be next to check.</li>
  <li><b>Repeat riders:</b> {int(riders.n_trips):,} trips came from {int(riders.n_riders):,} riders (up to
  {int(riders.max_trips_per_rider)} each), so trips aren't fully independent.</li>
  <li><b>Time and place:</b> the data ends in June 2024 and covers Chicago only.</li>
</ul>
"""

bands_pane = """
<p>Average earnings per hour in each 5 km band, recomputed live for the time of day picked in the explorer. Click a
column heading to sort. Shaded rows fall inside the explorer's distance range. A band needs at least 30 trips of each
kind to compare, which is why the two only meet at 15–25 km.</p>
<table class="t" id="bands"><thead><tr>
  <th class="sort" data-key="bin" aria-sort="ascending">Distance</th>
  <th class="sort r" data-key="air">Airport $/hr (trips)</th>
  <th class="sort r" data-key="city">City $/hr (trips)</th>
  <th class="sort r" data-key="gap">Airport minus city</th>
</tr></thead><tbody id="bands-body"></tbody></table>
<p class="src">From <code>queries/03_chicago_completed_trips.sql</code> via <code>analysis/regression.py</code> to
<code>data/regression_residuals.csv</code> (one row per trip), averaged in the dashboard</p>
"""

TABS = [("Distance bands", bands_pane), ("Tests", tests_pane), ("Regression", reg_pane),
        ("Assumption checks", assume_pane, "pane-assume"), ("Data and filters", data_pane),
        ("Next steps and limits", next_pane)]
tab_buttons = "".join(f'<button type="button" role="tab">{t[0]}</button>' for t in TABS)
tab_panes = "".join(f'<div class="pane" role="tabpanel" id="{t[2] if len(t) > 2 else ""}">{t[1]}</div>' for t in TABS)

html = f"""
<div class="top">
  <div>
    <h1>Airport vs. city trips, Chicago</h1>
    <p class="meta">BUS 310 final project by Justin Lee. {n_trips:,} completed RideShare trips, January 2022 to June 2024.</p>
  </div>
  <p class="legend">
    <span><i class="key air"></i><b>{int(A.n):,}</b> airport trips (start or end at O'Hare or Midway)</span>
    <span><i class="key city"></i><b>{int(N.n):,}</b> city trips</span>
  </p>
</div>

<div class="grid">
  <section class="panel verdict c5" style="--d:0ms">
    <p class="ask">Should Chicago steer drivers to O'Hare and Midway with airport bonuses?</p>
    <h2 class="answer">Airport trips earn more per hour only because they're longer</h2>
    <div class="bignum"><span class="v num">${gap:.0f}/hr less</span>
      <span class="l">than city trips of the same distance (likely between ${gap_lo:.0f} and ${gap_hi:.0f})</span></div>
    <p class="rec"><b>Do instead:</b> pilot a long-trip incentive in part of Chicago for a month and measure driver
    earnings per hour.</p>
  </section>

  <div class="kpis">
    <section class="panel kpi" style="--d:80ms">
      <span class="k">Raw airport premium</span>
      <span class="v">{count(eph_t.difference, money(eph_t.difference, True) + "/hr", 2, "+$", "/hr")}</span>
      {mini(A.mean_earnings_per_hour, N.mean_earnings_per_hour, money(A.mean_earnings_per_hour) + "/hr",
            money(N.mean_earnings_per_hour) + "/hr")}
      <span class="d">Average earnings per hour, before accounting for distance. t = {eph_t.t_stat:.1f},
      p {fmt_p(eph_t.p_value)}</span>
    </section>
    <section class="panel kpi" style="--d:140ms">
      <span class="k">Why: airport trips are longer</span>
      <span class="v">{count(longer, f"{longer:.1f}×", 1, "", "×")}</span>
      {mini(A.mean_distance_km, N.mean_distance_km, f"{A.mean_distance_km:.1f} km", f"{N.mean_distance_km:.1f} km")}
      <span class="d">Average trip distance. Longer trips earn more per hour, so distance has to be held equal.</span>
    </section>
    <section class="panel kpi" style="--d:200ms">
      <span class="k">Cancellations</span>
      <span class="v">p = {chi.p_value:.2f}</span>
      {mini(ca.cancel_rate, cn.cancel_rate, f"{ca.cancel_rate:.1%}", f"{cn.cancel_rate:.1%}")}
      <span class="d">Share of booked trips cancelled. No real difference (χ² = {chi.chi2:.2f}, df = {int(chi.dof)}).</span>
    </section>
  </div>

  <section class="panel c8" style="--d:120ms" aria-label="Same-distance explorer">
    <div class="phead">
      <h2>Same-distance explorer</h2>
      <p class="sub">Pick a distance range and time of day. Airport and city earnings recompute from {n_trips:,} trips.</p>
    </div>
    <div class="controls">
      <div class="ctl"><div class="lab">Time of day</div>
        <div class="seg" id="hours" role="tablist" aria-label="Time of day">{hour_buttons}</div></div>
      <div class="ctl"><div class="lab"><span>Distance range</span><b id="rng-lab">15–25 km</b></div>
        <div class="range"><div class="rail"></div><div class="fill" id="rng-fill"></div>
          <input type="range" id="rng-lo" min="0" max="45" step="1" value="15" aria-label="Shortest trip, km">
          <input type="range" id="rng-hi" min="0" max="45" step="1" value="25" aria-label="Longest trip, km"></div></div>
      <div class="ctl"><div class="lab"><span>What if: airport bonus</span><b id="bonus-lab">None</b></div>
        <div class="range bonus"><div class="rail"></div><div class="fill" id="bonus-fill"></div>
          <input type="range" id="bonus" min="0" max="25" step="1" value="0" aria-label="Airport bonus, dollars per hour"></div></div>
    </div>
    <div class="explore">
      <div class="chart" id="explore-chart"></div>
      <div class="readout" aria-live="polite">
        <span class="rk" id="ro-range">15–25 km, all day</span>
        <div class="row"><span><i class="key air"></i>Airport<span class="n" id="ro-air-n"></span></span>
          <span class="v num" id="ro-air"></span></div>
        <div class="row"><span><i class="key city"></i>City<span class="n" id="ro-city-n"></span></span>
          <span class="v num" id="ro-city"></span></div>
        <div class="gap"><span class="rk">Airport minus city, per hour</span><span class="v num" id="ro-gap"></span>
          <span class="ci" id="ro-ci"></span></div>
        <p class="say" id="ro-say"></p>
        <p class="rk" id="ro-bonus"></p>
      </div>
    </div>
    <div class="chartfoot">
      <button type="button" class="chip" id="trips-chip" aria-pressed="false"><span class="knob"></span>Show every trip</button>
      <button type="button" class="reset" id="reset">Reset to the tested comparison (15–25 km, all day)</button>
    </div>
    <p class="src">Lines: average per 5 km band, bands with 30+ trips. Gap and 95% CI: Welch comparison over the chosen
    range, the same method as <code>analysis/regression.py</code>'s tested 15–25 km check
    ({money(ov.difference)}/hr, p {fmt_p(ov.p_value)}).</p>
  </section>

  <div class="stack">
    <section class="panel model" style="--d:180ms">
      <div class="phead"><h2>Airport effect, three ways</h2></div>
      <p class="sub">Per hour, with 95% confidence interval. Switch to see the premium flip.</p>
      <div class="seg" id="models" role="tablist" aria-label="Estimate">{model_buttons}</div>
      <div class="mstat"><span class="v num" id="m-val"></span><span class="d" id="m-det"></span></div>
      <div class="chart" id="model-chart"></div>
      <p class="mnote" id="m-note"></p>
    </section>
    <section class="panel" id="compare" style="--d:240ms">
      <div class="phead"><h2>Airport vs. city, on average</h2></div>
      <div class="seg" id="metrics" role="tablist" aria-label="Measure" style="margin-top:0.8rem">{metric_buttons}</div>
      <p class="sub mtitle" style="margin-top:0.6rem">{METRICS[0][7]}</p>
      <div class="bars">
        <div class="barrow"><span class="name">Airport</span><div class="track2"><div class="bar air"></div><span class="val num"></span></div></div>
        <div class="barrow"><span class="name">City</span><div class="track2"><div class="bar city"></div><span class="val num"></span></div></div>
      </div>
      <p class="src">About {surge.loc['Airport', 'share_surge']:.0%} of trips surge in both groups and rider waits match
      (about {A.mean_wait_mins:.0f} min), so distance is what separates them.</p>
    </section>
  </div>

  <section class="panel c12" style="--d:300ms" aria-label="Statistics">
    <div class="phead"><h2>The statistics behind it</h2>
      <p class="sub">Every number comes from a saved SQL query and a Python script that checks it before saving.</p></div>
    <div class="tabs" role="tablist">{tab_buttons}</div>
    <div class="tabbody">{tab_panes}</div>
  </section>
</div>
<p class="foot">See README.md in the project repository to re-run everything from the database.</p>
"""

payload = {
    "html": html,
    "trips": trips[["distance_km", "earnings_per_hour", "airport", "pickup_hour", "fitted_B", "resid_B"]]
    .values.tolist(),
    "hourGroups": [{"label": g, "hours": h} for g, h in HOUR_GROUPS],
    "models": models,
    "flip": {"min": -22, "max": 14, "ticks": [-20, -10, 0, 10],
             "aria": (f"Airport effect per hour: {money(air_A.coef, True)} without distance, {money(air_C.coef, True)} "
                      f"with distance, {money(ov.difference, True)} in the direct 15 to 25 km check.")},
    "metrics": [{"air": m[1], "city": m[2], "dec": m[3], "pre": m[4], "suf": m[5], "unit": m[6], "title": m[7]}
                for m in METRICS],
    "explorerAria": ("Line chart of average earnings per hour by trip distance for airport and city trips. In the "
                     "shared 15 to 25 km range the airport line sits below the city line."),
}

dashboard = components.component(
    "airport_dashboard",
    html='<div class="dash"></div>',
    css=(HERE / "dashboard" / "dashboard.css").read_text(encoding="utf-8"),
    js=(HERE / "dashboard" / "dashboard.js").read_text(encoding="utf-8"),
)
dashboard(data=json.loads(json.dumps(payload, default=float)), key="dash")
