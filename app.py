"""BUS 310 final project dashboard: airport vs. city trips in Chicago.

Reads ONLY the result CSVs in data/ (written by the scripts in analysis/).
It never opens rideshare.db.
"""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "data"

# Design tokens. Chicago flag red and lake blue pass the color-blind checks
# (dataviz validator: deutan ΔE 21.7, contrast ≥ 3:1 on white).
INK = "#13294B"        # Chicago navy: text
MUTED = "#566A80"      # secondary text
MIST = "#EEF4F8"       # panels and shaded zones
RULE = "#D6E1EA"       # gridlines and hairlines
AIR = "#D4002A"        # airport trips (flag red)
CITY = "#2B87C0"       # non-airport trips (lake blue)
SEGMENTS = ["Airport", "Non-airport"]
SEG_SCALE = alt.Scale(domain=SEGMENTS, range=[AIR, CITY])
FONT = "Archivo"

st.set_page_config(page_title="Airport vs. City Trips | BUS 310", layout="centered")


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


def source(query: str, script: str, csv: str) -> None:
    st.html(f'<p class="src">Where these numbers come from: <code>queries/{query}</code>, '
            f'run by <code>analysis/{script}</code>, saved to <code>data/{csv}</code></p>')


def style(chart: alt.Chart) -> alt.Chart:
    """Shared chart look: quiet axes, hairline grid, the page's typeface."""
    return (chart.configure(font=FONT)
            .configure_view(stroke=None)
            .configure_axis(labelColor=MUTED, titleColor=MUTED, labelFontSize=12, titleFontSize=12,
                            titleFontWeight=500, gridColor=RULE, domainColor=RULE, tickColor=RULE)
            .configure_title(font=FONT, fontSize=16, fontWeight=700, color=INK, anchor="start",
                             subtitleColor=MUTED, subtitleFontSize=13, subtitlePadding=4, offset=14)
            .configure_legend(labelColor=INK, labelFontSize=12, titleColor=MUTED))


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

# ---------------------------------------------------------------------------
# Stylesheet
st.html(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..900&display=swap');

html, body, p, li, h1, h2, h3, h4, label, button, input, table, th, td,
[data-testid="stMarkdownContainer"], [data-testid="stMetricValue"], [data-testid="stCaptionContainer"] {{
  font-family: '{FONT}', system-ui, sans-serif;
}}
.block-container {{ max-width: 900px; padding-top: 3.5rem; padding-bottom: 5rem; }}
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li {{
  font-size: 1.05rem; line-height: 1.6; color: {INK};
}}
[data-testid="stHeaderActionElements"] {{ display: none; }}
h2 {{
  font-weight: 760 !important; font-stretch: 108%; letter-spacing: -0.01em;
  font-size: 1.85rem !important; line-height: 1.15 !important; color: {INK} !important;
  margin-top: 3.2rem !important; padding-bottom: 0.7rem !important;
}}
h3 {{ font-weight: 700 !important; font-stretch: 104%; font-size: 1.2rem !important; color: {INK} !important; }}
code {{ color: {INK} !important; background: {MIST} !important; font-size: 0.82em !important; }}
.src {{ font-size: 0.82rem; color: {MUTED}; margin: 0.4rem 0 0; line-height: 1.5; }}
.src code {{ font-size: 0.78rem !important; }}
:focus-visible {{ outline: 3px solid {CITY} !important; outline-offset: 2px; }}

/* Hero ------------------------------------------------------------------- */
.meta {{ font-size: 0.95rem; color: {MUTED}; margin: 0 0 1.1rem; }}
.hero-title {{
  font-weight: 850; font-stretch: 116%; font-size: clamp(2.3rem, 5.6vw, 3.5rem);
  line-height: 1.02; letter-spacing: -0.025em; color: {INK}; margin: 0 0 1.2rem; max-width: 15ch;
}}
.hero-dek {{ font-size: 1.2rem; line-height: 1.55; color: {INK}; max-width: 60ch; margin: 0 0 2.4rem; }}

/* The route: three stops that make the argument, drawn like a CTA line map. */
.route {{ position: relative; display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.5rem;
          padding-top: 2.6rem; margin: 0 0 2.2rem; list-style: none; }}
.route::before {{ content: ""; position: absolute; top: 1.15rem; left: 0.9rem; right: 0.9rem;
                  height: 8px; border-radius: 4px; background: {INK}; }}
.stop {{ position: relative; margin: 0; padding: 0; }}
.stop .dot {{ position: absolute; top: -2.25rem; left: 0; width: 26px; height: 26px; border-radius: 50%;
              background: #fff; border: 6px solid {INK}; box-sizing: border-box; }}
.stop .star {{ position: absolute; top: -2.6rem; left: -7px; width: 40px; height: 40px; background: #fff;
               clip-path: polygon(50% 2%, 61% 31%, 92% 26%, 72% 50%, 92% 74%, 61% 69%, 50% 98%, 39% 69%, 8% 74%, 28% 50%, 8% 26%, 39% 31%); }}
.stop .star::after {{ content: ""; position: absolute; inset: 5px; background: {AIR};
                      clip-path: polygon(50% 2%, 61% 31%, 92% 26%, 72% 50%, 92% 74%, 61% 69%, 50% 98%, 39% 69%, 8% 74%, 28% 50%, 8% 26%, 39% 31%); }}
.stop .num {{ display: block; font-weight: 820; font-stretch: 112%; font-size: 2.05rem;
              line-height: 1.05; color: {INK}; font-variant-numeric: tabular-nums; }}
.stop .what {{ display: block; font-size: 0.98rem; line-height: 1.45; color: {MUTED}; margin-top: 0.35rem; }}
.stop.end .num {{ color: {AIR}; }}
.verdict {{ border-left: 8px solid {INK}; padding: 0.2rem 0 0.2rem 1.1rem; margin: 0.4rem 0 0.6rem; }}
.verdict p {{ font-size: 1.12rem; line-height: 1.55; margin: 0; color: {INK}; }}

/* Facts in a row (segment sizes, test results) */
.facts {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 0;
          border-top: 2px solid {INK}; margin: 1rem 0 0.4rem; }}
.fact {{ padding: 0.9rem 1rem 0.9rem 0; }}
.fact + .fact {{ padding-left: 1rem; border-left: 1px solid {RULE}; }}
.fact b {{ display: block; font-weight: 800; font-stretch: 110%; font-size: 1.75rem; line-height: 1.1;
           color: {INK}; font-variant-numeric: tabular-nums; }}
.fact span {{ display: block; font-size: 0.92rem; color: {MUTED}; margin-top: 0.2rem; line-height: 1.4; }}
.key {{ display: inline-block; width: 0.75em; height: 0.75em; border-radius: 2px; margin-right: 0.35em;
        vertical-align: baseline; }}

/* Two measures of the same-distance gap */
.pair {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; margin: 1.2rem 0 0.6rem; }}
.measure {{ background: {MIST}; border-radius: 10px; padding: 1.1rem 1.2rem; }}
.measure b {{ display: block; font-weight: 820; font-stretch: 112%; font-size: 2rem; color: {AIR};
              line-height: 1.1; font-variant-numeric: tabular-nums; }}
.measure h4 {{ margin: 0 0 0.4rem; font-size: 1rem; font-weight: 700; color: {INK}; padding: 0; }}
.measure p {{ margin: 0.45rem 0 0; font-size: 0.95rem; line-height: 1.5; color: {INK}; }}

/* Recommendation ladder: a real sequence, so it is numbered */
.ladder {{ counter-reset: step; display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.4rem;
           margin: 1.2rem 0 0.5rem; padding: 0; list-style: none; }}
.ladder li {{ counter-increment: step; border-top: 4px solid {INK}; padding-top: 0.8rem; }}
.ladder li::before {{ content: counter(step); font-weight: 800; font-stretch: 112%; font-size: 1.1rem;
                      color: {MUTED}; display: block; margin-bottom: 0.2rem; }}
.ladder h4 {{ margin: 0 0 0.35rem; font-size: 1.15rem; font-weight: 760; color: {INK}; padding: 0; }}
.ladder p {{ margin: 0; font-size: 0.98rem; line-height: 1.5; color: {INK}; }}

table.plain {{ width: 100%; border-collapse: collapse; margin: 0.6rem 0; font-size: 0.95rem; }}
table.plain th {{ text-align: left; font-weight: 650; color: {MUTED}; border-bottom: 2px solid {INK};
                  padding: 0.45rem 0.6rem 0.45rem 0; }}
table.plain td {{ border-bottom: 1px solid {RULE}; padding: 0.5rem 0.6rem 0.5rem 0; vertical-align: top;
                  color: {INK}; line-height: 1.45; }}
table.plain td.n, table.plain th.n {{ text-align: right; font-variant-numeric: tabular-nums; }}

@media (max-width: 640px) {{
  .route {{ grid-template-columns: 1fr; padding-top: 0; padding-left: 2.6rem; gap: 1.6rem; }}
  .route::before {{ top: 0.6rem; bottom: 0.6rem; left: 0.55rem; right: auto; width: 8px; height: auto; }}
  .stop .dot {{ top: 0.15rem; left: -2.4rem; }}
  .stop .star {{ top: -0.35rem; left: -2.95rem; }}
  .pair, .ladder {{ grid-template-columns: 1fr; }}
  .facts {{ grid-template-columns: 1fr; }}
  .fact + .fact {{ border-left: none; padding-left: 0; border-top: 1px solid {RULE}; }}
}}
@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; animation: none !important; }} }}
</style>
""")

# Chicago flag star (six points), drawn in CSS because st.html strips inline SVG.
STAR = '<span class="star" role="img" aria-label="Chicago star"></span>'

# ---------------------------------------------------------------------------
# 1. Question, decision and answer
st.html(f"""
<p class="meta">BUS 310 final project by Justin Lee. Chicago RideShare trips, January 2022 to June 2024.</p>
<h1 class="hero-title">Airport trips pay more only because they're longer.</h1>
<p class="hero-dek">We asked whether airport trips earn drivers enough more than city trips to justify
steering drivers to O'Hare and Midway with bonuses, surge pricing or app prompts. They don't.</p>
<ol class="route" aria-label="The finding in three steps">
  <li class="stop"><span class="dot"></span>
    <span class="num">{money(eph_t.difference, signed=True)}/hr</span>
    <span class="what">Airport trips earn more per hour on average ({money(A.mean_earnings_per_hour)} vs.
    {money(N.mean_earnings_per_hour)}).</span></li>
  <li class="stop"><span class="dot"></span>
    <span class="num">{longer:.1f}× longer</span>
    <span class="what">But they're far longer trips: {A.mean_distance_km:.1f} km vs.
    {N.mean_distance_km:.1f} km on average.</span></li>
  <li class="stop end">{STAR}
    <span class="num">${gap_low:.0f}–{gap_high:.0f} less/hr</span>
    <span class="what">Compared with city trips of the same distance, airport trips earn less per hour.</span></li>
</ol>
<div class="verdict"><p><b>Recommendation:</b> don't fund airport-zone bonuses. Pilot a long-trip incentive
in part of Chicago and measure whether driver earnings per hour go up.</p></div>
""")

# ---------------------------------------------------------------------------
# 2. Segment definition and n
st.markdown("## Who is in the data")
st.markdown(
    "**Chicago trips only**, so price differences between cities don't blur the comparison. A trip is an "
    "**airport trip** if it starts **or** ends at O'Hare or Midway. Every other Chicago trip is a "
    "**city trip** (non-airport)."
)
st.html(f"""
<div class="facts">
  <div class="fact"><b>{int(A.n + N.n):,}</b><span>completed Chicago trips</span></div>
  <div class="fact"><b>{int(A.n):,}</b><span><i class="key" style="background:{AIR}"></i>airport trips</span></div>
  <div class="fact"><b>{int(N.n):,}</b><span><i class="key" style="background:{CITY}"></i>city trips</span></div>
</div>
""")
with st.expander("How many trips each filter keeps and drops"):
    rows = "".join(
        f"<tr><td>{r.description}</td><td class='n'>{int(r.n):,}</td>"
        f"<td class='n'>{'' if pd.isna(r.n_airport) else f'{int(r.n_airport):,}'}</td>"
        f"<td class='n'>{'' if pd.isna(r.n_non_airport) else f'{int(r.n_non_airport):,}'}</td>"
        f"<td class='n'>{'' if pd.isna(r.dropped_from_previous) else f'{int(r.dropped_from_previous):,}'}</td></tr>"
        for r in funnel.itertuples())
    st.html(f"<table class='plain'><tr><th>Filter step</th><th class='n'>Trips</th><th class='n'>Airport</th>"
            f"<th class='n'>City</th><th class='n'>Dropped</th></tr>{rows}</table>"
            "<p class='src'>Fares and the regression use completed trips. The cancellation test uses completed "
            "and cancelled trips. Trips still in progress are left out everywhere. No values were missing, "
            "so no other rows were removed.</p>")
source("02_chicago_segment_funnel.sql", "descriptives.py", "segment_funnel.csv")

# ---------------------------------------------------------------------------
# 3. Descriptives, with a metric switcher
st.markdown(f"## Airport trips cost riders {A.mean_fare / N.mean_fare:.1f}× as much, because they go {longer:.1f}× as far")

METRICS = {
    "Fare": ("mean_fare", "$", f"Airport trips cost {money(A.mean_fare - N.mean_fare)} more per ride",
             "Mean total fare per completed trip, US dollars"),
    "Distance": ("mean_distance_km", "km", f"Airport trips are {longer:.1f}× as long",
                 "Mean trip distance, kilometers"),
    "Trip time": ("mean_duration_mins", "min",
                  f"Airport trips take {A.mean_duration_mins / N.mean_duration_mins:.1f}× as long",
                  "Mean time from pickup to dropoff, minutes"),
    "Earnings per hour": ("mean_earnings_per_hour", "$",
                          f"Per hour, the gap shrinks to {money(A.mean_earnings_per_hour - N.mean_earnings_per_hour)}",
                          "Fare ÷ (rider wait + trip time), US dollars per hour"),
}
choice = st.segmented_control("Compare", list(METRICS), default="Fare", key="metric",
                              label_visibility="collapsed") or "Fare"
col, unit, title, subtitle = METRICS[choice]
d = desc.reset_index()[["segment", col]].assign(
    label=lambda x: x[col].map(lambda v: f"${v:,.2f}" if unit == "$" else f"{v:,.1f} {unit}"),
    name=lambda x: x.segment.map({"Airport": "Airport trips", "Non-airport": "City trips"}))
base = alt.Chart(d, title=alt.TitleParams(title, subtitle=subtitle)).encode(
    y=alt.Y("name:N", title=None, sort=["Airport trips", "City trips"],
            axis=alt.Axis(labelFontSize=14, labelColor=INK, labelFontWeight=600, ticks=False, domain=False)),
    x=alt.X(f"{col}:Q", title=None, scale=alt.Scale(zero=True), axis=alt.Axis(labels=False, grid=False, ticks=False, domain=False)),
)
bars = base.mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4, height=46).encode(
    color=alt.Color("segment:N", scale=SEG_SCALE, legend=None),
    tooltip=[alt.Tooltip("name:N", title="Segment"), alt.Tooltip("label:N", title=choice)])
labels = base.mark_text(align="left", dx=8, fontSize=18, fontWeight=700, color=INK).encode(text="label:N")
st.altair_chart(style((bars + labels).properties(height=170)), width="stretch")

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
    st.html(f"<table class='plain'><tr><th></th><th class='n'>Airport</th><th class='n'>City</th></tr>{rows}</table>")
st.markdown(
    f"**Surge pricing isn't the reason:** about {surge.loc['Airport', 'share_surge']:.0%} of trips surge in both "
    f"groups. Rider wait is the same too (about {A.mean_wait_mins:.0f} minutes). Distance is what separates them."
)
source("03_chicago_completed_trips.sql and 05_surge_by_segment.sql", "descriptives.py",
       "descriptives.csv, fare_ci.csv and surge_by_segment.csv")

# ---------------------------------------------------------------------------
# 4. T-test
st.markdown("## Both gaps are real, not chance")
st.html(f"""
<div class="facts">
  <div class="fact"><b>{money(fare_t.difference, signed=True)}</b><span>more per ride for airport trips.
  95% CI {money(fare_t.diff_ci95_low)} to {money(fare_t.diff_ci95_high)}; t = {fare_t.t_stat:.1f}, p {fmt_p(fare_t.p_value)}</span></div>
  <div class="fact"><b>{money(eph_t.difference, signed=True)}/hr</b><span>more per hour for airport trips.
  95% CI {money(eph_t.diff_ci95_low)} to {money(eph_t.diff_ci95_high)}; t = {eph_t.t_stat:.1f}, p {fmt_p(eph_t.p_value)}</span></div>
</div>
""")
st.markdown(
    "If airport and city trips really paid the same on average, gaps this big would almost never show up by "
    "chance. So both differences are real. But a t-test only says *that* airport trips pay more, not *why*. "
    "The next sections answer why."
)
st.caption(f"Welch's t-test, because the two groups have very different spreads (SD {money(A.sd_fare)} vs. "
           f"{money(N.sd_fare)}) and sizes. A pooled t-test assumes equal spreads.")
source("03_chicago_completed_trips.sql", "ttest.py", "ttest_results.csv")

# ---------------------------------------------------------------------------
# 5. Chi-squared
st.markdown("## Airport trips don't cancel more often")
st.html(f"""
<div class="facts">
  <div class="fact"><b>{chi_tab.loc['Airport', 'cancel_rate']:.1%}</b><span><i class="key" style="background:{AIR}"></i>of airport trips cancelled
  ({int(chi_tab.loc['Airport', 'cancelled'])} of {int(chi_tab.loc['Airport', 'total']):,})</span></div>
  <div class="fact"><b>{chi_tab.loc['Non-airport', 'cancel_rate']:.1%}</b><span><i class="key" style="background:{CITY}"></i>of city trips cancelled
  ({int(chi_tab.loc['Non-airport', 'cancelled'])} of {int(chi_tab.loc['Non-airport', 'total']):,})</span></div>
  <div class="fact"><b>p = {chi.p_value:.2f}</b><span>chi-squared = {chi.chi2:.2f}, df = {int(chi.dof)}. Not significant.</span></div>
</div>
""")
st.markdown(
    f"A difference of {abs(chi_tab.loc['Non-airport', 'cancel_rate'] - chi_tab.loc['Airport', 'cancel_rate']) * 100:.1f} "
    "percentage points is small enough to be chance. Cancellations are not a reason for or against steering "
    "drivers to the airport."
)
st.caption(f"Uses Yates' continuity correction (scipy's default for a 2×2 table). Without it, χ² = "
           f"{chi.chi2_no_correction:.2f}, p = {chi.p_value_no_correction:.2f}: same conclusion.")
source("04_chicago_cancellations.sql", "chisq.py", "chisq_table.csv and chisq_results.csv")

# ---------------------------------------------------------------------------
# 6. The key finding: same distance
st.markdown("## Compared at the same distance, airport trips earn less")
st.markdown(
    "Longer trips earn more per hour, and airport trips are the long ones. To be fair to the airport, compare "
    "trips of **the same length**. Airport trips run 15 to 43 km and city trips mostly stay under 18 km, so they "
    "only share the **15–25 km** range, shaded below. Inside it, the airport line sits lower."
)
show_all = st.toggle("Show every individual trip", value=False)

b = bins[bins.enough_trips].assign(
    name=lambda x: x.segment.map({"Airport": "Airport trips", "Non-airport": "City trips"}))
y_max = 200 if show_all else 100
x_axis = alt.X("bin_mid_km:Q", title="Trip distance (km)", scale=alt.Scale(domain=[0, 45], nice=False),
               axis=alt.Axis(values=list(range(0, 46, 5)), grid=False))
y_axis = alt.Y("mean_earnings_per_hour:Q", title="Earnings per hour ($)",
               scale=alt.Scale(domain=[0, y_max], clamp=True), axis=alt.Axis(format="$,.0f", tickCount=5))
band = alt.Chart(pd.DataFrame({"x": [15], "x2": [25]})).mark_rect(color=MIST).encode(x="x:Q", x2="x2:Q")
band_label = alt.Chart(pd.DataFrame({"x": [20], "t": ["Both kinds of trips"]})).mark_text(
    y=10, fontSize=12, fontWeight=600, color=MUTED).encode(x="x:Q", text="t:N")
hover = alt.selection_point(fields=["name"], on="pointerover", clear="pointerout")
lines = alt.Chart(b).mark_line(strokeWidth=3).encode(
    x=x_axis, y=y_axis, color=alt.Color("segment:N", scale=SEG_SCALE, legend=None),
    detail="name:N", opacity=alt.condition(hover, alt.value(1), alt.value(0.85)))
points = alt.Chart(b).mark_point(size=110, filled=True, stroke="white", strokeWidth=2).encode(
    x="bin_mid_km:Q", y="mean_earnings_per_hour:Q",
    color=alt.Color("segment:N", scale=SEG_SCALE, legend=None),
    tooltip=[alt.Tooltip("name:N", title="Segment"), alt.Tooltip("bin_label:N", title="Distance"),
             alt.Tooltip("mean_earnings_per_hour:Q", title="Mean earnings/hr", format="$,.2f"),
             alt.Tooltip("n:Q", title="Trips", format=",")],
).add_params(hover)
ends = b.sort_values("bin_mid_km").groupby("name").tail(1)
def end_label(segment: str, dy: int) -> alt.Chart:
    return alt.Chart(ends[ends.segment == segment]).mark_text(
        align="left", dx=10, dy=dy, fontSize=13, fontWeight=700).encode(
        x="bin_mid_km:Q", y="mean_earnings_per_hour:Q", text="name:N",
        color=alt.Color("segment:N", scale=SEG_SCALE, legend=None))


# The city label sits above its line end so it doesn't collide with the airport line.
end_labels = end_label("Airport", 0) + end_label("Non-airport", -16)
layers = [band, band_label]
if show_all:
    every = resid.assign(segment=resid.airport.map({1: "Airport", 0: "Non-airport"}))
    layers.append(alt.Chart(every).mark_circle(size=12, opacity=0.18).encode(
        x="distance_km:Q", y=alt.Y("earnings_per_hour:Q"),
        color=alt.Color("segment:N", scale=SEG_SCALE, legend=None)))
layers += [lines, points, end_labels]
dist_chart = alt.layer(*layers).properties(
    height=380, title=alt.TitleParams(
        "Where both kinds of trips exist, airport trips earn less per hour",
        subtitle="Mean earnings per hour by 5 km distance band. Bands with fewer than 30 trips are left out."))
st.altair_chart(style(dist_chart), width="stretch")
st.caption("Hover a point to see the band's average and how many trips it holds."
           + (" Points above $200/hr sit at the top edge." if show_all else ""))

st.html(f"""
<div class="pair">
  <div class="measure"><h4>Measured directly</h4><b>{money(ov.difference)}/hr</b>
    <p>Trips 15–25 km only: airport {money(ov.mean_eph_airport)} (n = {int(ov.n_airport):,}) vs. city
    {money(ov.mean_eph_non_airport)} (n = {int(ov.n_non_airport):,}). 95% CI {money(ov.diff_ci95_low)} to
    {money(ov.diff_ci95_high)}, p {fmt_p(ov.p_value)}. No model involved.</p></div>
  <div class="measure"><h4>Estimated by the regression</h4><b>{money(air_B.coef)}/hr</b>
    <p>Model B holds distance, rider wait and hour of day constant across all {int(fit.loc['B', 'n']):,} trips.
    95% CI {money(air_B.ci95_low)} to {money(air_B.ci95_high)}, p {fmt_p(air_B.p_value)}.</p></div>
</div>
""")
st.markdown(
    f"Both say the same thing: **at the same distance, airport trips earn less per hour.** The size is less "
    f"certain, somewhere around **${gap_low:.0f} to ${gap_high:.0f} an hour**. The regression's number is larger "
    "partly because it extends one straight line beyond the 15–25 km range the two groups share. The direct "
    "check is also cautious: its airport trips average "
    f"{ov.mean_distance_airport:.1f} km against {ov.mean_distance_non_airport:.1f} km for city trips, which "
    "favors the airport, and the airport still comes out behind."
)
source("03_chicago_completed_trips.sql", "regression.py", "distance_bins.csv and overlap_check.csv")

st.markdown("### How the regression shows the flip")
st.markdown(
    "Both models predict earnings per hour from the airport flag, rider wait and hour of day. "
    "Model B adds trip distance. Adding that one variable flips the airport effect from a premium to a penalty."
)
flip = pd.DataFrame({
    "model": ["Model A: without distance", "Model B: with distance"],
    "coef": [air_A.coef, air_B.coef], "low": [air_A.ci95_low, air_B.ci95_low],
    "high": [air_A.ci95_high, air_B.ci95_high],
    "label": [money(air_A.coef, signed=True) + "/hr", money(air_B.coef, signed=True) + "/hr"]})
fbase = alt.Chart(flip).encode(y=alt.Y("model:N", title=None, sort=None,
                                       axis=alt.Axis(labelLimit=260, labelFontSize=13, labelColor=INK,
                                                     ticks=False, domain=False)))
fchart = alt.layer(
    alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=MUTED, strokeDash=[4, 4]).encode(x="x:Q"),
    fbase.mark_rule(strokeWidth=3, color=INK).encode(
        x=alt.X("low:Q", title="Airport effect on earnings per hour (0 = no difference)",
                scale=alt.Scale(domain=[-22, 14]), axis=alt.Axis(format="$,.0f", values=list(range(-20, 13, 4)))),
        x2="high:Q"),
    fbase.mark_point(size=170, filled=True, stroke="white", strokeWidth=2).encode(
        x="coef:Q", color=alt.condition("datum.coef < 0", alt.value(AIR), alt.value(INK)),
        tooltip=[alt.Tooltip("model:N", title="Model"), alt.Tooltip("label:N", title="Airport effect"),
                 alt.Tooltip("low:Q", title="95% CI low", format="$,.2f"),
                 alt.Tooltip("high:Q", title="95% CI high", format="$,.2f")]),
    fbase.mark_text(dy=-18, fontSize=14, fontWeight=700, color=INK).encode(x="coef:Q", text="label:N"),
).properties(height=230, title=alt.TitleParams(
    "Adding distance flips the airport effect from +$9 to −$17 an hour",
    subtitle="Regression coefficient for airport trips, with its 95% confidence interval"))
st.altair_chart(style(fchart), width="stretch")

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
    f"**How to read it:** holding wait and hour of day constant, each extra km goes along with about "
    f"{money(dist_B.coef)} more per hour, and each extra minute of rider wait with about "
    f"{money(abs(wait_A.coef))} less. Model B explains {fit.loc['B', 'r_squared']:.0%} of the variation in "
    "earnings per hour; the rest comes from things the data doesn't record, like traffic. Model B assumes trip "
    "distance is known before the trip, which is reasonable because apps estimate the route at booking."
)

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
         "Compared averages by distance band (chart above)",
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
source("03_chicago_completed_trips.sql", "regression.py",
       "regression_coefficients.csv, regression_fit.csv, regression_diagnostics.csv and regression_residuals.csv")

# ---------------------------------------------------------------------------
# 7. Recommendation
st.markdown("## What to do")
st.html(f"""
<ol class="ladder">
  <li><h4>What we found</h4><p>Airport trips earn {money(eph_t.difference)} more per hour only because they're
  {longer:.1f}× longer. At the same distance they earn about ${gap_low:.0f}–{gap_high:.0f} less per hour.</p></li>
  <li><h4>Why it matters</h4><p>An airport-zone bonus would pay drivers to take trips that earn less per hour
  than city trips of the same length. It would spend money without raising earnings.</p></li>
  <li><h4>What to do next</h4><p>The driver-incentives team should skip airport bonuses and pilot a long-trip
  incentive in part of Chicago for a month, comparing earnings per hour, long-trip acceptance and cancellations
  with the rest of the city.</p></li>
</ol>
""")
st.markdown(
    "This is evidence of a relationship, not proof of cause, so the recommendation is a **pilot**, not a "
    "city-wide rollout. The pilot is the test that would show cause."
)

# ---------------------------------------------------------------------------
# 8. Limitations
st.markdown("## What this analysis can't tell us")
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
st.html(f"<p class='src' style='margin-top:3rem'>Every number on this page comes from a saved SQL query and "
        f"Python script in the project repository, and each script checks its results before saving them. "
        f"See README.md to re-run everything.</p>")
