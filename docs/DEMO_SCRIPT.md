# Two-minute RetailPulse demonstration

Prepare the running app before the timer. Use the labeled offline sample, or explicitly select a completed full-UCI snapshot. Do not present synthetic figures as real-retailer results. Keep `AUDIT_REPORT.md` open for the closing evidence.

| Time | Action and understandable narration |
|---|---|
| 0–15 seconds | Show the source label. “RetailPulse turns historical invoice lines into a reproducible analytics snapshot. This screen is the offline synthetic demo; the separately verified full-UCI run contains over a million accepted lines.” |
| 15–35 seconds | Executive overview: change a country/date filter and show net revenue changing. “Net revenue retains signed returns. Unknown customers stay in revenue, even though we cannot analyze their personal purchase history.” |
| 35–50 seconds | Briefly navigate Sales, Products and Geography. “These are different aggregations of the same cleaned lines, not hardcoded chart totals. Downloads contain source-labeled aggregates; costs and profit are not available.” |
| 50–70 seconds | Customers: point to rules and cohort retention. “RFM describes positive-purchase behavior. Cohorts mean first observed purchase in the selection, not first-ever purchase. Global clustering diagnostics are labeled separately.” |
| 70–95 seconds | Forecast: point to its global-scope warning and test table. “Models are selected on validation, then evaluated on an untouched final block. In the real UCI run, the selected Holt–Winters model actually loses to seasonal naive on final-test MAE. I report that rather than claim an improvement.” |
| 95–110 seconds | Data quality: show raw/duplicate/quarantine/clean reconciliation. “A failed refresh must not replace usable data with partially written results. Regression tests cover model/database/publication failures and mixed source identifiers.” |
| 110–120 seconds | Show the audit/evidence files. “The repository includes executable tests and reproducibility instructions. Power BI has real exports and a manual guide, not a claimed tested PBIX. This is a portfolio application, not a production deployment.” |

If questioned, stop the timer and explain a specific SQL query, a regression test or the validation/test boundary. Never substitute a rehearsed claim for an execution result.
