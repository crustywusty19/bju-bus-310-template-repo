# AI Disclosure

## AI tools used

- **Claude in the claude.ai app:** planning and analysis. I used it to shape the research question and segment, plan the statistical tests, and run first-pass numbers that became the verification targets the scripts must reproduce.
- **Claude Code (in VS Code):** building the repository. It wrote the SQL queries, Python scripts, dashboard and documentation, working from my written project brief.

## Summary of prompts

I gave Claude Code one written brief covering:

- My approved research question, business decision and exact Chicago airport segment definition (from Checkpoint 2)
- The variable definitions (`wait_mins`, `earnings_per_hour`, `pickup_hour`, `airport`) and which trip statuses to use
- The required statistics: Welch t-test, chi-squared test plus a descriptive table, and regressions A and B
- Verification targets: numbers I had already computed, which every script had to reproduce, with instructions to stop and tell me if anything didn't match
- James's Checkpoint 1 and 2 feedback to fix (repo workflow, surge comparison against non-airport trips, the $60 threshold)
- Working rules: treat the database as read-only, save every query as a `.sql` file, report n and dropped rows after every filter, explain results in plain language, commit in small steps and ask before pushing

Then I worked through it step by step, reviewing at each check-in (setup, queries, analysis results, dashboard, docs). Decisions I made at check-ins included forking the course template into this folder, keeping my planning notes out of the repo, and dropping the $60 fare threshold because it wasn't tied to the steering decision.

## Parts of the work the AI built

| Part | Built by |
|---|---|
| Research question, segment definition, choice of tests | Me, with planning help from Claude in claude.ai |
| Verification targets (section 5 of my brief) | Me, with Claude in claude.ai |
| `queries/*.sql` (all 5 queries) | Claude Code |
| `analysis/*.py` (descriptives, t-tests, chi-squared, regression, `db.py`) | Claude Code |
| Regression diagnostics (Breusch-Pagan test, HC3 robust p-values, residual plot) | Claude Code, added to answer likely questions about assumptions |
| `app.py` dashboard: layout, charts and wording | Claude Code; reviewed by me |
| Dashboard redesign (Chicago-flag colors, route-line headline, interactive charts) and changes to match the course judging guide (finding-style titles, causal wording, pilot framing, assumption table) | Claude Code, at my request; reviewed by me |
| Master-dashboard rebuild after my teacher's feedback (dark layout, clear hierarchy, distance and bonus sliders, time-of-day filter, model switcher, statistics tabs) | Claude Code, at my request; the live explorer was checked against the tested 15–25 km result |
| Same-distance check (comparing trips 15–25 km long) | Claude Code noticed the two groups barely overlap in distance and added this check |
| `README.md`, `AGENTS.md`, `CLAUDE.md`, this file | Claude Code; reviewed by me |
| Recommendation and interpretation | Me; Claude Code drafted the wording |
| Reflection paper | Me (AI used only to outline and fact-check numbers) |

## How I checked the AI's work

- Every script compares its results to the targets I computed independently and stops if any number differs.
- Claude Code flagged that the regression's −$16.94/hr partly relies on extending a straight line beyond the distances both groups share. Instead of hiding that, the dashboard shows a direct same-distance check (−$7.10/hr) next to the model.
- In a final review I asked Claude Code to audit every number. It confirmed they all reconcile, found that a curved-distance regression gives −$10.88/hr (so the straight line overstates the gap), and caught a wrong claim that airport trips earn less per km (they charge more per km but are slower). I changed the headline from "$7–17/hr less" to "about $7/hr less (likely $3–11)" and fixed the wording.
- During the build, checks caught and fixed: a double-rounding error (the dashboard showed 14.8% instead of 14.9%), a wrong explanation of the regression residuals (they come from surge-priced trips, not short trips), and a broken `requirements.txt` line.
- I reviewed the dashboard at each check-in before it was published.
