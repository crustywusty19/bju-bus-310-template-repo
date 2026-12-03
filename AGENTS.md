# Project
BUS 310 RideShare analysis (Justin Lee, Fall 2026).

**Question:** Do airport trips earn drivers enough more per ride than regular city trips to justify steering more drivers toward airport zones?
**Decision:** Use bonuses, surge pricing or app prompts to steer drivers toward airport zones, or keep them in the city?

**Segment (use this exact definition everywhere):** Chicago trips (pickup city = 'Chicago'; trips never cross cities). A trip is an **airport trip** if its pickup **or** dropoff location has `zone_type = 'airport'` (O'Hare or Midway). Every other Chicago trip is **non-airport**.

# Analysis plan
- Primary outcome: earnings per hour. Fare, distance, duration and surge are treated as drivers of it.
- Hypothesis test: Welch t-test (`scipy.stats.ttest_ind(equal_var=False)`) on `total_fare`, and on earnings/hour, airport vs. non-airport.
- Regression A: `earnings_per_hour ~ airport + wait_mins + C(pickup_hour)` (statsmodels OLS formula).
- Regression B: A + `distance_km` (assumes the route distance is known at booking).
- Chi-squared (`scipy.stats.chi2_contingency`): cancellation rate, airport vs. non-airport. Also a descriptive statistics table.

# Variable definitions
- `wait_mins` = (`started_at` − `requested_at`) in minutes. This is the rider's wait for pickup, **not** airport queue time.
- `earnings_per_hour` = `total_fare` / ((`wait_mins` + `duration_mins`) / 60)
- `pickup_hour` = hour of `requested_at`, treated as categorical
- `airport` = 1 if the pickup or dropoff zone_type is 'airport', else 0
- Fares and the regression use `status = 'completed'`. The chi-squared test uses completed + cancelled. Exclude `in_progress` everywhere.
- There is no airport queue-time column and no driver-pay column. `total_fare` is what the rider pays.

# Rules
- The database is read-only. Never try to change it. Open it with `file:rideshare.db?mode=ro`.
- Save every SQL query I rely on as a .sql file in queries/ before relying on it.
- Run t-tests, chi-squared and regression in Python (analysis/), not in SQL.
- After every filter or join, report n and how many rows were dropped.
- Before new work, reproduce the baseline: 16,827 completed trips, mean fare $35.93, SD $26.44.
- Each analysis script writes a small CSV to data/. The dashboard (app.py) reads only data/ and never opens the database.
- Don't make up results. If a number doesn't match the verified targets, stop and say why.
- Explain results in plain language. Every number must be defensible out loud.
- Commit in small steps with clear messages. Ask before pushing.
- Never write passwords or keys into files.
- Keep requirements.txt and README.md up to date.

# Commands
- Install: pip install -r requirements.txt
- Dashboard: streamlit run app.py
