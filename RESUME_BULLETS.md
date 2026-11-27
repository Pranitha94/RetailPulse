# Verified resume bullets — RetailPulse

Use the bullets relevant to the role. These describe executed portfolio work, not a production deployment or commercial impact. Evidence: `reports/MEASURED_RESULTS.json`, `reports/UCI_VALIDATION.json`, and `reports/VERIFICATION.md`.

- Built a reproducible Python retail ETL pipeline processing **1,067,371 historical UCI invoice lines** into **1,027,017 accepted transactions**, preserving signed returns/cancellations and reconciling duplicate and quarantine counts.
- Designed and populated a **five-table PostgreSQL star schema**; reconciled **£19,013,462.70 net revenue** with Pandas and Power BI-ready fact exports, and tested repeat-load idempotence and transactional rollback.
- Authored and executed **10 reusable SQL analyses** covering revenue, growth, order value, repeat purchase, RFM, cohort retention, product/country rankings, and returns/cancellations.
- Developed a **seven-page Streamlit/Plotly dashboard** with date/country filters, scope-aware customer analysis, forecasting, data-quality reconciliation, and aggregate CSV downloads; captured the running application on both synthetic and full historical data.
- Compared **KMeans and agglomerative clustering for 5,878 known purchasers** using standardized log-RFM features; measured silhouette scores of **0.3641** and **0.3307**, respectively, on a reproducible 2,000-customer evaluation sample.
- Evaluated seasonal-naive and Holt–Winters revenue forecasting on **739 calendar days**, with separate chronological validation and final-test windows; reported that the seasonal-naive baseline achieved lower final-test MAE (**£10,880.10/day**) than the validation-selected Holt–Winters model (**£13,590.86/day**).
- Added regression coverage for numeric overflow, literal file identifiers, snapshot failures and database isolation; delivered **104 passing tests with zero skips or failures** in a fresh native Python 3.11 clone environment, clean Ruff checks and an exercised empty Docker application. Verified the same **104-test** suite and PostgreSQL sample workflow in Linux GitHub Actions on the exact published implementation. Supplied Power BI relationships/DAX and a manual report-construction guide, without claiming an executed PBIX.

## Claims not supported by this project

Do not claim sales/profit uplift, business cost savings, production users, forecast improvement over the baseline, a deployed Power BI report, a generated PBIX, or an unmeasured model accuracy percentage. CI success is recorded separately only after the remote workflow is inspected.
