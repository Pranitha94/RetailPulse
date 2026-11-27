# RetailPulse — Completion report

> **Current corrective acceptance:** the independent review passed and a fresh-clone candidate passed 104 tests with zero skips/failures. Full-source, PostgreSQL, empty-container and browser checks passed. Implementation `333d6ccce699f0c21c6a5c04de1b348bfae433eb` is published; GitHub Actions run **46048379602** passed **104 tests** and the PostgreSQL sample CLI. A later documentation-only evidence commit keeps executable hashes unchanged. See [AUDIT_REPORT.md](AUDIT_REPORT.md) and [structured results](reports/AUDIT_RESULTS.json). The earlier delivery below is historical, not approval of subsequent changes.

## Historical delivery snapshot

## Delivery status

**Implemented, exercised, independently reviewed and published.** The implementation is in `Pranitha94/RetailPulse`, branch `main`.

Implementation commit: `3268cde153e50d3fb448eae51e7dbde43702291b`.

GitHub Actions run **45857823074** completed **successfully** on that exact implementation commit. Its real log reports **73 passed in 19.02s**, with no skipped tests. Native Windows acceptance separately reported **73 passed in 141.49s**, and Ruff passed. The documentation-only evidence follow-up does not alter the reviewed implementation and reuses its canonical code hashes.

## Delivered modules

- Reproducible UCI Online Retail II download/all-sheet ingestion, SHA-256 provenance, signed return/cancellation handling, missing-identity preservation, exact-duplicate policy, quarantine and reconciled quality reports.
- Deterministic five-table PostgreSQL star schema, transactional full-snapshot loading, repeat-load and rollback tests, and Power BI-ready CSV exports.
- Ten executable PostgreSQL analyses covering revenue, growth, order value, repeat purchases, RFM, cohorts, rankings, cancellations and returns.
- RFM business rules, KMeans/agglomerative clustering comparison, chronological forecast validation/final holdout, seasonal-naive baseline and Statsmodels Holt–Winters.
- Seven Streamlit/Plotly pages with date/country filters, scope-aware customer analysis, clearly global forecasting, quality reconciliation and spreadsheet-hardened aggregate downloads.
- Isolated local sample mode, environment configuration, pinned dependencies, a non-root Docker application, PostgreSQL Compose service, and real GitHub Actions CI.
- Source/license attribution, Mermaid architecture/schema diagrams, dictionary, SQL guide, interview preparation, limitations, Power BI relationships/DAX/manual build guide, business insights and verified resume bullets.
- Six actual running-application screenshots, separately labeled synthetic sample and full historical UCI data. No screenshots or metrics were fabricated.

## Measured full-source results

| Measure | Verified value |
|---|---:|
| Original source lines | 1,067,371 |
| Accepted fact lines | 1,027,017 |
| Exact business duplicates removed | 34,335 |
| Invalid lines quarantined | 6,019 |
| Signed net revenue | £19,013,462.698 |
| Positive-line gross | £20,476,260.448 |
| Returns magnitude | £1,462,797.750 |
| Known positive purchasers | 5,878 |
| Countries / product codes | 43 / 4,931 |

PostgreSQL fact counts, unique line IDs, exact net revenue, monthly SQL/Pandas results and exported Power BI fact rows/revenue reconcile. Corrected full-source acceptance reused **every unchanged original workbook row** from a hash-verified local parsed cache; no sample or synthetic data substituted for the source.

## Forecast result and limitations

The validation-selected Holt–Winters model had final-test MAE **£13,590.86/day**, versus **£10,880.10/day** for seasonal naive. The selected model was **24.91% worse** on final-test MAE. This result is preserved rather than presented as an improvement. Forecast continuation dates follow the historical dataset, not the current year. No prediction intervals, profit, costs, inventory, causal uplift or confirmed churn labels are invented.

## Runtime verification

A genuinely empty, non-editable Docker container automatically created its configured default synthetic snapshot, rendered all seven pages with charts, and generated the sample only once. A missing external snapshot remained an actionable error. The corrected running demo authenticated using its normal Compose database configuration and was read back **healthy**; its HTTP health endpoint returned `ok`.

The local synthetic demo uses **port 8505** because another application owns 8501. That existing application was not stopped. Access the running demo at `http://127.0.0.1:8505`; it is explicitly labeled synthetic. For a clean restart or the full-UCI dashboard, follow [README](README.md). This is a local demo and source publication, **not a claimed cloud production deployment**.

## Manual boundary: Power BI

Power BI Desktop was not installed. Five real star-schema CSV exports, relationship instructions, date-calendar completion, documented DAX and manual dashboard construction steps are supplied in [docs/POWER_BI.md](docs/POWER_BI.md). **No PBIX, executed DAX result or published Power BI report is claimed.** Creating and validating that optional Desktop report remains manual.

## Evidence

- [Verification and encountered failures/recovery](reports/VERIFICATION.md)
- [Actual remote CI result](reports/CI_RESULT.json)
- [Independent source-review approval and canonical hashes](reports/CODE_REVIEW.json)
- [Review findings and tested corrections](reports/REVIEW_RESOLUTION.md)
- [Measured aggregate results](reports/MEASURED_RESULTS.json)
- [Corrected full-source execution](reports/CORRECTED_FULL_RUN.json)
- [SQL/export reconciliation](reports/UCI_VALIDATION.json)
- [Business insights](reports/BUSINESS_INSIGHTS.md)
- [Verified resume bullets](RESUME_BULLETS.md)

Raw/customer-level data, credentials, local environment/database files, local hostnames/private user-profile paths and internal execution traces are not published. There are no known unresolved implementation blockers within the documented scope. The remaining caveats and production next steps are in [docs/LIMITATIONS.md](docs/LIMITATIONS.md).
