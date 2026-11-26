# RetailPulse implementation plan

## Acceptance phases
1. Inspect environment; create isolated Python 3.10+ environment and reproducible dependency configuration. Write and execute a failing test for a first vertical ETL slice, then implement and exercise sample ingestion.
2. Implement cleaning and quality reporting preserving negative revenue for returns/cancellations, deterministic idempotent ETL, PostgreSQL star schema and reusable SQL analytics. Test financial reconciliation and database repeat ingestion.
3. Implement customer RFM segments and clustering comparison; chronological forecasting with naive baseline, Statsmodels model and actual held-out metrics. Test leakage boundaries and deterministic behavior.
4. Deliver seven Streamlit dashboard pages with filters, exports, explanations and actual model plots; exercise using Streamlit AppTest and a running browser where available.
5. Provide Power BI star exports, relationships, documented DAX and manual dashboard construction steps unless actual PBIX creation is supported.
6. Complete Docker Compose, GitHub Actions, architecture/schema diagrams, dictionary, README, source attribution/license, interview guide, actual business insights, screenshots, limitations and measured RESUME_BULLETS.md.
7. Run core tests and sample end-to-end, run full UCI dataset if practical on laptop, inspect changes and publish repository to requested GitHub account if authenticated. Read back remote commit and CI status. Clearly report any blocked/unexecuted checks.

## Environment observations
- Windows host; bash shell with native C:/ and D:/ paths required for native executable arguments.
- System Python 3.14.9 has no pip; bare pip uses a mismatched interpreter. Use project .venv and explicit interpreter for all commands.
- Existing Python 3.10 interpreter available in a local Conda environment (use to create project-local venv, never modify the existing environment).
- PostgreSQL 16 tools installed. Docker CLI available but engine not running at initial check.
- Codex CLI authenticated. gh CLI not on PATH at initial check; inspect standard install path and existing credential availability without displaying credentials.

## Nonnegotiable conventions
- No invented profit, costs, inventory or measured results. Synthetic sample mode must be prominently labeled.
- Customer IDs are public pseudonymous UCI identifiers; do not publish local credentials or private personal information. Keep downloaded raw data and local environment out of git.
- Prefer local CSV sample execution without database for first-run usability, PostgreSQL for warehouse mode.
- Net revenue includes returns once, with explicit cancellation sign policy and anomalies quarantined/documented.
- Use tests before implementation in vertical slices, record actual RED/GREEN commands. No fabricated screenshots, PBIX, CI or forecast performance claims.
- Dataset: UCI Online Retail II, DOI 10.24432/C5CG6D, https://archive.ics.uci.edu/dataset/502/online+retail+ii ; CC BY 4.0. Source archive https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip .
