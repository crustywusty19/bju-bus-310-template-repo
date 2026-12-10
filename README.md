# BUS 310 RideShare Final Project

**Author:** Justin Lee (forked from James Labadorf's template)

**Business question:** Do airport trips earn drivers enough more per ride than regular city trips to justify steering more drivers toward airport zones?  
**Decision:** Should the company use bonuses, surge pricing or app prompts to steer drivers toward airport zones, or keep them in the city?  
**Segment:** Chicago trips. A trip is an *airport trip* if its pickup **or** dropoff zone has `zone_type = 'airport'` (O'Hare or Midway). Every other Chicago trip is *non-airport*.  
**Live dashboard:** https://bus310-airport-trips.streamlit.app

## Main finding

Airport trips pay more per ride ($49.43 vs. $16.68) and per hour ($59.94 vs. $50.63), but only because they are much longer (25.1 km vs. 7.4 km). Compared with city trips of the same distance, airport trips earn **less** per hour: **about $7/hr less** ($7.10, 95% CI $3.27 to $10.94 less), measured directly on the 15–25 km trips both groups share. A regression that lets distance curve gives $10.88/hr less; the straight-line Regression B gives $16.94/hr less but overstates the gap, because earnings don't rise with distance in a straight line. Airport trips charge slightly more per km but are slower, so each hour earns less. **Recommendation:** don't pay airport-zone bonuses; pilot a long-trip incentive and measure driver earnings per hour. This is a relationship, not proof of cause, so the next step is a pilot rather than a city-wide rollout.

## How to re-run this project

You need Python 3.12 and the course database `rideshare.db` in the project root. The database is included in the course template repo; open it read-only and never change it. The scripts open it in read-only mode.

1. Create and activate a Python 3.12 virtual environment:
   ```bash
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # Mac / Linux:        source .venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the analysis scripts in this order from the project root. Each script runs its saved SQL queries from `queries/` (through `analysis/db.py`), prints n and the results, writes CSVs to `data/`, and checks every number against the verified targets. If anything doesn't match, the script stops with `STOP: ... do not match targets`.
   ```bash
   python analysis/descriptives.py
   python analysis/ttest.py
   python analysis/chisq.py
   python analysis/regression.py
   ```
   Each script should end with `All checks match the verified targets.`
4. Launch the dashboard. It reads only the CSVs in `data/` and never opens the database.
   ```bash
   streamlit run app.py
   ```

## Rows kept and dropped at each filter

| Step | Trips | Airport | Non-airport | Dropped |
|---|---|---|---|---|
| All trips (all cities) | 20,000 | | | |
| Chicago trips (any status) | 4,693 | 1,790 | 2,903 | 15,307 (other cities) |
| Chicago, completed + cancelled (chi-squared test) | 4,643 | 1,768 | 2,875 | 50 (in progress) |
| Chicago, completed only (fares, t-tests, regression) | 3,979 | 1,531 | 2,448 | 664 (cancelled) |

Source: `queries/02_chicago_segment_funnel.sql` → `analysis/descriptives.py` → `data/segment_funnel.csv`

## Where each number comes from

| Number on the dashboard | Value | Query | Script | CSV in `data/` |
|---|---|---|---|---|
| Class baseline: completed trips, mean fare, SD | 16,827; $35.93; $26.44 | `01_baseline_completed_fares.sql` | `descriptives.py` | (printed check only) |
| Segment sizes and rows dropped | 3,979 = 1,531 + 2,448 | `02_chicago_segment_funnel.sql` | `descriptives.py` | `segment_funnel.csv` |
| Mean / median / SD fare | $49.43 / $41.56 / $23.48 vs. $16.68 / $13.11 / $11.97 | `03_chicago_completed_trips.sql` | `descriptives.py` | `descriptives.csv` |
| Mean distance, trip time, rider wait | 25.14 km, 44.88 min, 6.97 min vs. 7.41 km, 13.41 min, 6.98 min | `03_chicago_completed_trips.sql` | `descriptives.py` | `descriptives.csv` |
| Mean earnings per hour | $59.94 vs. $50.63 | `03_chicago_completed_trips.sql` | `descriptives.py` | `descriptives.csv` |
| 95% CI for mean airport fare | $48.25 to $50.61 (df = 1,530) | `03_chicago_completed_trips.sql` | `descriptives.py` | `fare_ci.csv` |
| Share of trips with surge > 1 | 24.4% vs. 23.7% | `05_surge_by_segment.sql` | `descriptives.py` | `surge_by_segment.csv` |
| Repeat riders | 3,979 trips from 936 riders (max 29) | `03_chicago_completed_trips.sql` | `descriptives.py` | `rider_repeats.csv` |
| Welch t-test, fare | difference $32.75, t = 50.6, p < 0.001 | `03_chicago_completed_trips.sql` | `ttest.py` | `ttest_results.csv` |
| Welch t-test, earnings per hour | difference $9.31, t = 9.5, p < 0.001 | `03_chicago_completed_trips.sql` | `ttest.py` | `ttest_results.csv` |
| Cancellation rates | 13.4% (237 / 1,768) vs. 14.9% (427 / 2,875) | `04_chicago_cancellations.sql` | `chisq.py` | `chisq_table.csv` |
| Chi-squared test | χ² = 1.75, df = 1, p = 0.19 | `04_chicago_cancellations.sql` | `chisq.py` | `chisq_results.csv` |
| Regression A: airport, wait, R² | +$9.11/hr, −$2.41/hr per min, R² = 0.36 | `03_chicago_completed_trips.sql` | `regression.py` | `regression_coefficients.csv`, `regression_fit.csv` |
| Regression B: airport, distance, R² | −$16.94/hr, +$1.47/hr per km, R² = 0.43 | `03_chicago_completed_trips.sql` | `regression.py` | `regression_coefficients.csv`, `regression_fit.csv` |
| Curved-distance check (Model B with a 5-part B-spline for distance) | −$10.88/hr (95% CI −$14.00 to −$7.76), R² = 0.45 | `03_chicago_completed_trips.sql` | `regression.py` | `regression_coefficients.csv` (model `B_curve`), `regression_fit.csv` |
| Why airport trips earn less at 15–25 km: fare per km and minutes per km | $2.09 vs. $1.95 per km; 2.24 vs. 1.74 min per km | `03_chicago_completed_trips.sql` | `regression.py` | `overlap_check.csv` |
| Residual checks (Breusch-Pagan, HC3 robust p-values, Durbin-Watson in time order, airport–distance correlation), residual plot and histogram | BP p < 0.001; airport still p < 0.001 with HC3; DW = 1.81; r = 0.85 | `03_chicago_completed_trips.sql` | `regression.py` | `regression_diagnostics.csv`, `regression_coefficients.csv`, `regression_residuals.csv` |
| Same-distance check: earnings per hour by 5 km band | e.g. 15–20 km: airport $46.14 vs. city $56.85 | `03_chicago_completed_trips.sql` | `regression.py` | `distance_bins.csv` |
| Same-distance check: trips 15–25 km only (Welch t-test) | −$7.10/hr (95% CI −$10.94 to −$3.27), p < 0.001; n = 816 airport, 233 city | `03_chicago_completed_trips.sql` | `regression.py` | `overlap_check.csv` |
| Same-distance explorer (any distance range or time of day, picked by the viewer) | At the default 15–25 km, all day: −$7.10/hr (95% CI −$10.94 to −$3.27), matching `overlap_check.csv` | `03_chicago_completed_trips.sql` | `regression.py` (trip rows); averaged live in `dashboard/dashboard.js` with the same Welch method | `regression_residuals.csv` |
| Assumption checks: fare skew; smallest chi-squared expected count | skew 2.0 / 2.2; 253 | `03`, `04` | `ttest.py`, `chisq.py` | `ttest_results.csv`, `chisq_results.csv` |

## Variable definitions

All of these are computed once, in `queries/03_chicago_completed_trips.sql`.

- `airport` = 1 if the pickup or dropoff `zone_type` is `'airport'`, else 0
- `wait_mins` = `started_at` − `requested_at`, in minutes (the rider's wait for pickup, **not** airport queue time)
- `earnings_per_hour` = `total_fare` / ((`wait_mins` + `duration_mins`) / 60)
- `pickup_hour` = hour of `requested_at`, treated as categorical in the regression
- Fares, t-tests and regression use `status = 'completed'`. The chi-squared test uses completed + cancelled. `in_progress` is excluded everywhere.

## Methods

- **Hypothesis test:** Welch two-sample t-test (`scipy.stats.ttest_ind(equal_var=False)`), airport vs. non-airport, on fare and on earnings per hour. Welch is used because the groups have very different spreads and sizes.
- **Third component:** chi-squared test of independence (`scipy.stats.chi2_contingency`, with scipy's default Yates correction for a 2×2 table) on cancellation rate, plus the descriptive statistics table.
- **Regression:** OLS with `statsmodels` formulas.
  - A: `earnings_per_hour ~ airport + wait_mins + C(pickup_hour)`
  - B: A + `distance_km`. This assumes route distance is known at booking, since apps estimate it then.
- **Same-distance check (no model):** airport trips run 15–43 km and city trips mostly under 18 km, so they share only the 15–25 km range. Model B's single distance slope extends beyond that range, so the dashboard also compares the two groups directly within 15–25 km (Welch t-test) and by 5 km band. Both point the same way; the direct check gives a smaller gap.

## Limitations

- No airport queue-time column, so real airport earnings per hour are probably even lower than shown.
- `total_fare` is what the rider pays, not driver take-home pay. There is no commission column.
- The data ends in June 2024.
- Some riders take many trips, so trips are not fully independent.
- Regression B assumes distance is known at booking.
- Chicago only.

## Project layout

- `queries/`: every SQL query relied on (one `.sql` file each)
- `analysis/`: Python scripts for descriptives, t-tests, chi-squared and regression (`db.py` is the shared read-only query runner)
- `data/`: small result CSVs read by the dashboard
- `app.py`: Streamlit dashboard (formats every tested number and writes every sentence)
- `dashboard/`: the JavaScript and CSS that draw the dashboard. Its explorer recomputes averages from the trip rows in `data/regression_residuals.csv` for the distance range and time of day the viewer picks; at the default settings it reproduces the tested 15–25 km result exactly
- `AGENTS.md`: standing instructions for AI coding tools (`CLAUDE.md` points to it)
- `AI_DISCLOSURE.md`: AI tools used, prompt summary and AI-built parts
