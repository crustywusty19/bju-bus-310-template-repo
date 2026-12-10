"""BUS 310 final project dashboard: airport vs. city trips in Chicago.

Reads ONLY the result CSVs in data/ (written by the scripts in analysis/).
It never opens rideshare.db.

The first screen is one custom component (dashboard/dashboard.js and .css) so the charts can
draw in smoothly. This file formats every number and writes every sentence; the component only
draws. The Details panels underneath use plain Streamlit.
"""
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
import streamlit.components.v2 as components

HERE = Path(__file__).parent
DATA = HERE / "data"

# Design tokens. Chicago flag red and lake blue pass the color-blind checks
# (dataviz validator: deutan ΔE 21.7, contrast ≥ 3:1 on white).
INK = "#13294B"        # Chicago navy: text
MUTED = "#566A80"      # secondary text
MIST = "#EEF4F8"       # panels and shaded zones
RULE = "#D6E1EA"       # gridlines and hairlines
AIR = "#D4002A"        # airport trips (flag red)
CITY = "#2B87C0"       # non-airport trips (lake blue)
SEG_SCALE = alt.Scale(domain=["Airport", "Non-airport"], range=[AIR, CITY])
FONT = "Archivo"

st.set_page_config(page_title="Airport vs. City Trips | BUS 310", layout="wide")


@st.cache_data
def load(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / name)


def fmt_p(p: float) -> str:
    return "< 0.001" if p < 0.001 else f"= {p:.2f}"


def money(x: float, signed: bool = False) -> str:
    s = f"${abs(x):,.2f}"
    if signed:
        return ("+" if x >= 0 else "−") + s
    return ("−" if x < 0 else "") + s


def count(value: float, text: str, dec: int = 2, pre: str = "", suf: str = "") -> str:
    """A number that counts up when its panel scrolls into view. `text` is the final value,
    so the page reads correctly even before (or without) the animation."""
    return (f'<span data-count="{abs(value)}" data-dec="{dec}" data-pre="{pre}" data-suf="{suf}">'
            f'{text}</span>')


def src(query: str, script: str, csv: str) -> str:
    return (f'<p class="src">From <code>queries/{query}</code> via <code>analysis/{script}</code> '
            f'→ <code>data/{csv}</code></p>')


def style(chart: alt.Chart) -> alt.Chart:
    """Shared look for the Altair charts in the Details panels."""
    return (chart.configure(font=FONT)
            .configure_view(stroke=None)
            .configure_axis(labelColor=MUTED, titleColor=MUTED, labelFontSize=12, titleFontSize=12,
                            titleFontWeight=500, gridColor=RULE, domainColor=RULE, tickColor=RULE)
            .configure_title(font=FONT, fontSize=15, fontWeight=700, color=INK, anchor="start",
                             subtitleColor=MUTED, subtitleFontSize=12, subtitlePadding=4, offset=12))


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
resid = load("regression_residuals.csv")
riders = load("rider_repeats.csv").iloc[0]
bins = load("distance_bins.csv")
ov = load("overlap_check.csv").iloc[0]

A, N = desc.loc["Airport"], desc.loc["Non-airport"]
coef = coefs.set_index(["model", "term"])
air_A, air_B = coef.loc[("A", "airport")], coef.loc[("B", "airport")]
dist_B, wait_A = coef.loc[("B", "distance_km")], coef.loc[("A", "wait_mins")]
fare_t, eph_t = tt.loc["Fare ($)"], tt.loc["Earnings per hour ($)"]
gap_low, gap_high = abs(ov.difference), abs(air_B.coef)
longer = A.mean_distance_km / N.mean_distance_km
ca, cn = chi_tab.loc["Airport"], chi_tab.loc["Non-airport"]

# ---------------------------------------------------------------------------
# Page-level styles: font, page width and the Details panels. The dashboard's own styles
# live in dashboard/dashboard.css, inside the component.
st.html(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..900&display=swap');
html, body, p, li, h1, h2, h3, h4, label, button, input, table, th, td, summary,
[data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"] {{
  font-family: '{FONT}', system-ui, sans-serif;
}}
.block-container {{ max-width: 1180px; padding-top: 3.2rem; padding-bottom: 5rem; }}
[data-testid="stHeaderActionElements"] {{ display: none; }}
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li {{
  font-size: 1rem; line-height: 1.6; color: {INK};
}}
h2 {{ font-family: '{FONT}', system-ui, sans-serif !important; font-weight: 760 !important; font-stretch: 106%; font-size: 1.5rem !important; color: {INK} !important;
      margin-top: 3rem !important; }}
code {{ color: {INK} !important; background: {MIST} !important; font-size: 0.82em !important; }}
[data-testid="stExpander"] details {{ border: none; border-top: 1px solid {RULE}; border-radius: 0; }}
[data-testid="stExpander"] summary {{ padding-left: 0; font-weight: 650; }}
[data-testid="stExpander"] summary:hover {{ color: {CITY}; }}
[data-testid="stExpander"] summary p {{ font-size: 1.05rem !important; font-weight: 650; }}
[data-testid="stExpanderDetails"] {{ padding-left: 0; }}
:focus-visible {{ outline: 3px solid {CITY} !important; outline-offset: 2px; }}
.src {{ font-size: 0.82rem; color: {MUTED}; margin: 0.4rem 0 0; line-height: 1.5; }}
.src code {{ font-family: inherit; font-weight: 600; background: none !important; padding: 0; }}
table.plain {{ width: 100%; border-collapse: collapse; margin: 0.4rem 0 0.8rem; font-size: 0.95rem; }}
table.plain th {{ text-align: left; font-weight: 650; color: {MUTED}; border-bottom: 2px solid {INK};
                  padding: 0.45rem 0.6rem 0.45rem 0; }}
table.plain td {{ border-bottom: 1px solid {RULE}; padding: 0.5rem 0.6rem 0.5rem 0; vertical-align: top;
                  color: {INK}; line-height: 1.45; }}
table.plain td.n, table.plain th.n {{ text-align: right; font-variant-numeric: tabular-nums; }}
</style>
""")

# ---------------------------------------------------------------------------
# The dashboard (first screen)
STAR = '<span class="star" role="img" aria-label="Chicago star"></span>'

METRICS = [
    ("Fare", A.mean_fare, N.mean_fare, 2, "$", "", "$",
     f"Airport trips cost riders {money(A.mean_fare - N.mean_fare)} more per ride"),
    ("Distance", A.mean_distance_km, N.mean_distance_km, 1, "", " km", "km",
     f"Airport trips are {longer:.1f}× as long"),
    ("Time", A.mean_duration_mins, N.mean_duration_mins, 1, "", " min", "min",
     f"Airport trips take {A.mean_duration_mins / N.mean_duration_mins:.1f}× as long"),
    ("Per hour", A.mean_earnings_per_hour, N.mean_earnings_per_hour, 2, "$", "", "$",
     f"Per hour of work, the gap shrinks to {money(A.mean_earnings_per_hour - N.mean_earnings_per_hour)}"),
]
first = METRICS[0]
seg_buttons = "".join(
    f'<button type="button" role="tab" aria-selected="{"true" if i == 0 else "false"}">{m[0]}</button>'
    for i, m in enumerate(METRICS))

top_cancel = max(ca.cancel_rate, cn.cancel_rate)


def cancel_row(name: str, cls: str, row: pd.Series) -> str:
    w = row.cancel_rate / top_cancel * 70
    return (f'<div class="barrow"><span class="name">{name}</span><div class="track2">'
            f'<div class="bar {cls}" data-w="{w:.2f}"></div>'
            f'<span class="val" data-count="{row.cancel_rate * 100}" data-dec="1" data-pre="" data-suf="%">'
            f'{row.cancel_rate:.1%}</span></div></div>')


html = f"""
<header>
  <p class="meta">BUS 310 final project by Justin Lee. Chicago RideShare trips, January 2022 to June 2024.</p>
  <h1>Airport trips pay more only because they're longer.</h1>
  <p class="dek">Should Chicago steer drivers to O'Hare and Midway with bonuses or app prompts? The data says no.</p>
  <ol class="route" aria-label="The finding in three steps">
    <li class="track" aria-hidden="true"></li>
    <li class="stop"><span class="dot"></span>
      <span class="num">{count(eph_t.difference, money(eph_t.difference, signed=True) + "/hr", 2, "+$", "/hr")}</span>
      <span class="what">Airport trips earn more per hour on average ({money(A.mean_earnings_per_hour)} vs.
      {money(N.mean_earnings_per_hour)}).</span></li>
    <li class="stop"><span class="dot"></span>
      <span class="num">{count(longer, f"{longer:.1f}× longer", 1, "", "× longer")}</span>
      <span class="what">But they're far longer trips: {A.mean_distance_km:.1f} km vs. {N.mean_distance_km:.1f} km.</span></li>
    <li class="stop end">{STAR}
      <span class="num">${gap_low:.0f}–{gap_high:.0f} less/hr</span>
      <span class="what">Compared with city trips of the same distance, airport trips earn less per hour.</span></li>
  </ol>
  <p class="rec"><b>Recommendation:</b> don't fund airport-zone bonuses. Pilot a long-trip incentive in part of
  Chicago and measure whether driver earnings per hour go up.</p>
  <p class="legend">
    <span><i class="key air"></i><b>{int(A.n):,}</b> airport trips (start or end at O'Hare or Midway)</span>
    <span><i class="key city"></i><b>{int(N.n):,}</b> city trips (every other Chicago trip)</span>
    <span>Completed trips only</span>
  </p>
</header>

<div class="grid">
  <section class="panel span7 reveal" id="p-dist">
    <h2>Compared at the same distance, airport trips earn less per hour</h2>
    <p class="sub">Average earnings per hour by 5 km distance band. The two kinds of trips only overlap at
    15–25 km (shaded). Hover a point for its numbers.</p>
    <div class="chart" id="dist"></div>
    <button type="button" class="chip" aria-pressed="false"><span class="knob"></span>Show all {len(resid):,} trips</button>
    {src("03_chicago_completed_trips.sql", "regression.py", "distance_bins.csv")}
  </section>

  <section class="panel span5 reveal" id="p-flip">
    <h2>Adding distance turns the airport premium into a penalty</h2>
    <p class="sub">Airport effect on earnings per hour, with 95% confidence intervals</p>
    <div class="chart" id="flip"></div>
    <p class="note">The true gap is likely between ${gap_low:.0f} and ${gap_high:.0f} an hour. The direct check uses no
    model; the regression's figure is larger partly because it stretches one straight line past 15–25 km.</p>
    {src("03_chicago_completed_trips.sql", "regression.py", "regression_coefficients.csv, overlap_check.csv")}
  </section>

  <section class="panel span4 reveal" id="p-metric">
    <h2>Airport trips cost riders {A.mean_fare / N.mean_fare:.1f}× as much because they go {longer:.1f}× as far</h2>
    <div class="seg" role="tablist" aria-label="Choose what to compare">{seg_buttons}</div>
    <p class="sub mtitle swap">{first[7]}</p>
    <div class="bars">
      <div class="barrow"><span class="name">Airport</span><div class="track2"><div class="bar air"></div>
        <span class="val" data-dec="2" data-pre="$" data-suf="">{money(first[1])}</span></div></div>
      <div class="barrow"><span class="name">City</span><div class="track2"><div class="bar city"></div>
        <span class="val" data-dec="2" data-pre="$" data-suf="">{money(first[2])}</span></div></div>
    </div>
    <p class="note">Surge pricing and rider wait are the same in both groups (about
    {surge.loc['Airport', 'share_surge']:.0%} of trips surge; waits about {A.mean_wait_mins:.0f} min).</p>
    {src("03_chicago_completed_trips.sql", "descriptives.py", "descriptives.csv")}
  </section>

  <section class="panel span4 reveal" id="p-tests">
    <h2>Both gaps are real, not chance</h2>
    <div class="stat"><span class="big">{count(fare_t.difference, money(fare_t.difference, signed=True), 2, "+$")}</span>
      <span class="det">more per ride. 95% CI {money(fare_t.diff_ci95_low)} to {money(fare_t.diff_ci95_high)};
      t = {fare_t.t_stat:.1f}, p {fmt_p(fare_t.p_value)}</span></div>
    <div class="stat"><span class="big">{count(eph_t.difference, money(eph_t.difference, signed=True) + "/hr", 2, "+$", "/hr")}</span>
      <span class="det">more per hour. 95% CI {money(eph_t.diff_ci95_low)} to {money(eph_t.diff_ci95_high)};
      t = {eph_t.t_stat:.1f}, p {fmt_p(eph_t.p_value)}</span></div>
    <p class="note">Welch's t-tests. They show <i>that</i> airport trips pay more, not <i>why</i>; the distance
    charts show why.</p>
    {src("03_chicago_completed_trips.sql", "ttest.py", "ttest_results.csv")}
  </section>

  <section class="panel span4 reveal" id="p-cancel">
    <h2>Airport trips don't cancel more often</h2>
    <p class="sub">Share of booked trips that were cancelled</p>
    <div class="bars">{cancel_row("Airport", "air", ca)}{cancel_row("City", "city", cn)}</div>
    <div class="stat"><span class="big">p = {chi.p_value:.2f}</span>
      <span class="det">Chi-squared = {chi.chi2:.2f}, df = {int(chi.dof)}, n = {int(chi.n):,}. Not significant:
      a {abs(cn.cancel_rate - ca.cancel_rate) * 100:.1f}-point gap is small enough to be chance.</span></div>
    {src("04_chicago_cancellations.sql", "chisq.py", "chisq_results.csv")}
  </section>

  <section class="panel span7 reveal" id="p-do">
    <h2>What to do</h2>
    <ol class="ladder">
      <li><b>Skip airport bonuses</b><span>They'd pay drivers to take trips that earn less per hour than city
      trips of the same length.</span></li>
      <li><b>Pilot a long-trip incentive</b><span>The driver-incentives team runs it in part of Chicago for
      one month.</span></li>
      <li><b>Measure, then decide</b><span>Compare earnings per hour, long-trip acceptance and cancellations
      with the rest of the city.</span></li>
    </ol>
    <p class="note">This shows a relationship, not proof of cause, so the next step is a pilot, not a city-wide
    rollout.</p>
  </section>

  <section class="panel span5 reveal" id="p-limits">
    <h2>What this can't tell us</h2>
    <ul class="limits">
      <li><b>Airport queue time</b> isn't recorded, so real airport earnings per hour are probably even lower.</li>
      <li><b>Driver pay:</b> fares are what riders pay; we assume driver pay moves with them.</li>
      <li><b>Why</b> airport trips earn less per km (traffic? slow pickup areas?) needs GPS data.</li>
      <li><b>Repeat riders:</b> {int(riders.n_trips):,} trips came from {int(riders.n_riders):,} riders.</li>
    </ul>
  </section>
</div>
"""

ok_bins = bins[bins.enough_trips].sort_values("bin_mid_km")
series = []
# The city label sits above its last point so it doesn't cross the airport line.
for seg, name, cls, dx, dy, anchor in [("Non-airport", "City trips", "city", 0, -18, "middle"),
                                       ("Airport", "Airport trips", "air", 12, 0, "start")]:
    s = ok_bins[ok_bins.segment == seg]
    series.append({"name": name, "cls": cls, "dx": dx, "dy": dy, "anchor": anchor, "points": [
        {"x": r.bin_mid_km, "y": round(r.mean_earnings_per_hour, 2), "n": int(r.n), "label": r.bin_label}
        for r in s.itertuples()]})

payload = {
    "html": html,
    "metrics": [{"name": m[0], "air": m[1], "city": m[2], "dec": m[3], "pre": m[4], "suf": m[5],
                 "unit": m[6], "title": m[7]} for m in METRICS],
    "distance": {
        "ymax": 140, "ystep": 35, "series": series,
        "trips": resid[["distance_km", "earnings_per_hour", "airport"]].round(1).values.tolist(),
        "aria": (f"Line chart of earnings per hour by trip distance. In the shared 15 to 25 km range the airport "
                 f"line sits below the city line."),
    },
    "flip": {
        "min": -22, "max": 14, "ticks": [-20, -10, 0, 10],
        "rows": [
            {"label": "Regression without distance", "v": air_A.coef, "lo": air_A.ci95_low, "hi": air_A.ci95_high,
             "cls": "ink"},
            {"label": "Regression with distance", "v": air_B.coef, "lo": air_B.ci95_low, "hi": air_B.ci95_high,
             "cls": "air"},
            {"label": "Direct check, 15–25 km trips only", "v": ov.difference, "lo": ov.diff_ci95_low,
             "hi": ov.diff_ci95_high, "cls": "air"},
        ],
        "aria": (f"Airport effect: {money(air_A.coef, True)} per hour without distance, {money(air_B.coef, True)} "
                 f"with distance, {money(ov.difference, True)} in the direct 15 to 25 km check."),
    },
}

dashboard = components.component(
    "airport_dashboard",
    html='<div class="dash"></div>',
    css=(HERE / "dashboard" / "dashboard.css").read_text(encoding="utf-8"),
    js=(HERE / "dashboard" / "dashboard.js").read_text(encoding="utf-8"),
)
dashboard(data=json.loads(json.dumps(payload, default=float)), key="dash")

# ---------------------------------------------------------------------------
# Details: the full statistics, for anyone who wants to check the work.
st.markdown("## Details")

with st.expander("Who is in the data: every filter step"):
    rows = "".join(
        f"<tr><td>{r.description}</td><td class='n'>{int(r.n):,}</td>"
        f"<td class='n'>{'' if pd.isna(r.n_airport) else f'{int(r.n_airport):,}'}</td>"
        f"<td class='n'>{'' if pd.isna(r.n_non_airport) else f'{int(r.n_non_airport):,}'}</td>"
        f"<td class='n'>{'' if pd.isna(r.dropped_from_previous) else f'{int(r.dropped_from_previous):,}'}</td></tr>"
        for r in funnel.itertuples())
    st.html(f"<table class='plain'><tr><th>Filter step</th><th class='n'>Trips</th><th class='n'>Airport</th>"
            f"<th class='n'>City</th><th class='n'>Dropped</th></tr>{rows}</table>"
            "<p class='src'>Chicago only, so price differences between cities don't blur the comparison. Fares and "
            "the regression use completed trips; the cancellation test uses completed and cancelled trips. Trips "
            "still in progress are left out. No values were missing, so no other rows were removed.</p>"
            "<p class='src'>From <code>queries/02_chicago_segment_funnel.sql</code> via "
            "<code>analysis/descriptives.py</code> → <code>data/segment_funnel.csv</code></p>")

with st.expander("Every descriptive statistic, side by side"):
    lines = [
        ("Trips (n)", f"{int(A.n):,}", f"{int(N.n):,}"),
        ("Mean fare", money(A.mean_fare), money(N.mean_fare)),
        ("Median fare", money(A.median_fare), money(N.median_fare)),
        ("SD of fare", money(A.sd_fare), money(N.sd_fare)),
        ("95% CI for the mean fare", f"{money(ci.loc['Airport', 'ci95_low'])} to {money(ci.loc['Airport', 'ci95_high'])}",
         f"{money(ci.loc['Non-airport', 'ci95_low'])} to {money(ci.loc['Non-airport', 'ci95_high'])}"),
        ("Mean distance", f"{A.mean_distance_km:.2f} km", f"{N.mean_distance_km:.2f} km"),
        ("Mean trip time", f"{A.mean_duration_mins:.2f} min", f"{N.mean_duration_mins:.2f} min"),
        ("Mean rider wait for pickup", f"{A.mean_wait_mins:.2f} min", f"{N.mean_wait_mins:.2f} min"),
        ("Mean earnings per hour", money(A.mean_earnings_per_hour), money(N.mean_earnings_per_hour)),
        ("Share of trips with surge pricing", f"{surge.loc['Airport', 'share_surge']:.1%}",
         f"{surge.loc['Non-airport', 'share_surge']:.1%}"),
    ]
    rows = "".join(f"<tr><td>{a}</td><td class='n'>{b}</td><td class='n'>{c}</td></tr>" for a, b, c in lines)
    st.html(f"<table class='plain'><tr><th></th><th class='n'>Airport</th><th class='n'>City</th></tr>{rows}</table>"
            "<p class='src'>Earnings per hour = fare ÷ (rider wait + trip time). From "
            "<code>queries/03_chicago_completed_trips.sql</code> and <code>05_surge_by_segment.sql</code> via "
            "<code>analysis/descriptives.py</code> → <code>data/descriptives.csv</code>, <code>fare_ci.csv</code>, "
            "<code>surge_by_segment.csv</code></p>")

with st.expander("Test details: t-tests and chi-squared"):
    st.markdown(
        f"- **Welch's t-test**, because the two groups have very different spreads (fare SD {money(A.sd_fare)} vs. "
        f"{money(N.sd_fare)}) and sizes. A pooled t-test assumes equal spreads.\n"
        f"- **Chi-squared** uses Yates' continuity correction (scipy's default for a 2×2 table). Without it, "
        f"χ² = {chi.chi2_no_correction:.2f}, p = {chi.p_value_no_correction:.2f}: same conclusion.\n"
        f"- Cancellations: airport {int(ca.cancelled)} of {int(ca.total):,}; city {int(cn.cancelled)} of "
        f"{int(cn.total):,}."
    )

with st.expander("The regression table, and how to read it"):
    reg = [("Airport trip (vs. city)", "airport"), ("Rider wait, per minute", "wait_mins"),
           ("Distance, per km", "distance_km"), ("Intercept", "Intercept")]
    cells = []
    for label, term in reg:
        row = [label]
        for m in ["A", "B"]:
            if (m, term) in coef.index:
                c = coef.loc[(m, term)]
                row.append(f"{money(c.coef, signed=True)} <span style='color:{MUTED}'>(p {fmt_p(c.p_value)})</span>")
            else:
                row.append(f"<span style='color:{MUTED}'>not in model</span>")
        cells.append(row)
    cells += [["Hour of day (23 categories)", "included", "included"],
              ["R²", f"{fit.loc['A', 'r_squared']:.2f}", f"{fit.loc['B', 'r_squared']:.2f}"],
              ["Trips (n)", f"{int(fit.loc['A', 'n']):,}", f"{int(fit.loc['B', 'n']):,}"]]
    rows = "".join(f"<tr><td>{a}</td><td class='n'>{b_}</td><td class='n'>{c}</td></tr>" for a, b_, c in cells)
    st.html(f"<table class='plain'><tr><th>Earnings per hour, in dollars</th><th class='n'>Model A</th>"
            f"<th class='n'>Model B</th></tr>{rows}</table>")
    st.markdown(
        f"Holding wait and hour of day constant, each extra km goes with about {money(dist_B.coef)} more per hour, "
        f"and each extra minute of rider wait with about {money(abs(wait_A.coef))} less. Model B explains "
        f"{fit.loc['B', 'r_squared']:.0%} of the variation in earnings per hour; the rest comes from things the data "
        "doesn't record, like traffic. Model B assumes distance is known before the trip, which is reasonable "
        "because apps estimate the route at booking.\n\n"
        f"**The same-distance check:** trips 15–25 km only, airport {money(ov.mean_eph_airport)} "
        f"(n = {int(ov.n_airport):,}) vs. city {money(ov.mean_eph_non_airport)} (n = {int(ov.n_non_airport):,}): "
        f"{money(ov.difference)}/hr, 95% CI {money(ov.diff_ci95_low)} to {money(ov.diff_ci95_high)}, "
        f"p {fmt_p(ov.p_value)}. Its airport trips average {ov.mean_distance_airport:.1f} km against "
        f"{ov.mean_distance_non_airport:.1f} km, which favors the airport, and the airport still comes out behind."
    )
    st.html("<p class='src'>From <code>queries/03_chicago_completed_trips.sql</code> via "
            "<code>analysis/regression.py</code> → <code>data/regression_coefficients.csv</code>, "
            "<code>regression_fit.csv</code>, <code>overlap_check.csv</code></p>")

with st.expander("What the methods assume, and how each was checked"):
    checks = [
        ("Clean data", "No missing, duplicate or impossible values",
         "Counted blanks; checked min and max; compared trip time with timestamps",
         "Nothing missing; rider waits 2–12 min; trip times match timestamps. No rows removed."),
        ("t-tests", "Trips are independent; averages behave normally",
         f"Fare skew {tt.loc['Fare ($)', 'skew_airport']:.1f} (airport) and {tt.loc['Fare ($)', 'skew_non_airport']:.1f} (city)",
         f"Fares are right-skewed, but with {int(A.n):,} and {int(N.n):,} trips the averages are reliable."),
        ("Chi-squared", "Each trip in one cell; expected counts at least 5",
         "Looked at the expected-count table",
         f"Smallest expected count is {chi.min_expected_count:.0f}, far above 5."),
        ("Regression: straight line", "Earnings rise with distance at one steady rate",
         "Compared averages by distance band (first chart)",
         "Not fully: city earnings level off after about 5 km while airport earnings keep climbing. "
         "That's why the direct same-distance check is shown next to the model."),
        ("Regression: even spread", "Residuals spread about the same everywhere",
         "Breusch-Pagan test; residual plot below",
         f"Spread widens for higher predictions (p {fmt_p(diag.loc['B', 'breusch_pagan_p'])}). Re-ran with HC3 robust "
         f"errors: airport still p {fmt_p(air_B.p_value_hc3)}."),
        ("Regression: bell-shaped residuals", "Residuals roughly bell-shaped",
         "Histogram below",
         f"Right-skewed (skew {diag.loc['B', 'residual_skew']:.1f}), driven by surge-priced trips. With "
         f"{int(fit.loc['B', 'n']):,} trips the coefficients are still reliable."),
        ("Regression: independence", "Residuals don't follow a pattern over time",
         "Durbin-Watson test with trips in time order",
         f"{diag.loc['B', 'durbin_watson_time_order']:.2f} (2 means no pattern). Repeat riders remain a limit."),
        ("Regression: distinct predictors", "Predictors aren't near-copies of each other",
         "Correlation between the airport flag and distance",
         f"High (r = {diag.loc['B', 'max_abs_corr_airport_distance']:.2f}). It causes the flip and widens the "
         "airport estimate's uncertainty, which is why the direct check matters."),
    ]
    rows = "".join(f"<tr><td><b>{a}</b></td><td>{b_}</td><td>{c}</td><td>{d_}</td></tr>" for a, b_, c, d_ in checks)
    st.html(f"<table class='plain'><tr><th>Method</th><th>Assumes</th><th>How we checked</th><th>Result</th></tr>"
            f"{rows}</table>")
    r = resid.assign(segment=resid.airport.map({1: "Airport", 0: "Non-airport"}))
    rc1, rc2 = st.columns(2)
    rplot = alt.Chart(r, title=alt.TitleParams("Residuals vs. predictions", subtitle="Model B; spread widens to the right")
                      ).mark_circle(size=12, opacity=0.3).encode(
        x=alt.X("fitted_B:Q", title="Predicted $/hr", scale=alt.Scale(zero=False)),
        y=alt.Y("resid_B:Q", title="Residual ($/hr)"),
        color=alt.Color("segment:N", scale=SEG_SCALE, legend=None),
        tooltip=[alt.Tooltip("segment:N", title="Segment"), alt.Tooltip("fitted_B:Q", title="Predicted", format="$,.2f"),
                 alt.Tooltip("resid_B:Q", title="Residual", format="$,.2f")]).properties(height=260)
    hist = alt.Chart(r, title=alt.TitleParams("Residual histogram", subtitle="Model B; long right tail")
                     ).mark_bar(color=INK, cornerRadiusTopLeft=2, cornerRadiusTopRight=2).encode(
        x=alt.X("resid_B:Q", bin=alt.Bin(step=10), title="Residual ($/hr)"),
        y=alt.Y("count():Q", title="Trips"),
        tooltip=[alt.Tooltip("resid_B:Q", bin=alt.Bin(step=10), title="Residual"),
                 alt.Tooltip("count():Q", title="Trips", format=",")]).properties(height=260)
    rc1.altair_chart(style(rplot), width="stretch")
    rc2.altair_chart(style(hist), width="stretch")

with st.expander("Everything else this analysis can't tell us"):
    st.markdown(
        "- **Why airport trips earn less per km.** Traffic and slow airport pickup areas are possible reasons, but "
        "the data can't show which. GPS speed data would.\n"
        "- **Airport queue time.** Drivers often wait in an airport lot before a pickup, and the data doesn't record "
        "it. Real airport earnings per hour are probably *even lower* than shown.\n"
        "- **Driver take-home pay.** `total_fare` is what the rider pays; there's no commission column. We assume "
        "driver pay moves with the fare.\n"
        "- **Other explanations.** Day of the week and O'Hare vs. Midway aren't in the model. Both would be next "
        "to check.\n"
        f"- **Repeat riders.** {int(riders.n_trips):,} trips came from {int(riders.n_riders):,} riders (up to "
        f"{int(riders.max_trips_per_rider)} each), so trips aren't fully independent.\n"
        "- **Time and place.** The data ends in June 2024 and covers Chicago only."
    )

st.html("<p class='src' style='margin-top:2.5rem'>Every number on this page comes from a saved SQL query and "
        "Python script in the project repository, and each script checks its results before saving them. "
        "See README.md to re-run everything.</p>")
