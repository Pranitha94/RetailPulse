# Limitations and responsible interpretation

This is a reproducible portfolio application, not a production accounting system, proof of a commercial intervention, or a current retail forecast service. Capabilities in source code and configuration must be distinguished from actual executed checks in [VERIFICATION.md](../reports/VERIFICATION.md).

## Source and observation window

- The sample is seeded synthetic data, not an anonymized UCI extract. Its artificial mix, smoothness, customer behavior, and model errors have no commercial interpretation. Every exported/reporting surface should retain its source label.
- The UCI source is historical, retailer-specific observational data. Source metadata is not this project's completed-run result. Full-run totals belong in measured reports and resume bullets only after execution.
- First/last source days, months, and years may be partial. Calendar completion does not repair truncated collection. Growth across unequal windows can mislead.
- Missing calendar dates are treated as zero net revenue for forecasting. The code does not distinguish no trading from missing collection. The exported date dimension is observed-only and must be expanded for Power BI classic time intelligence.
- The downloader hashes cached bytes but does not verify a publisher-signed reference checksum. It has no general retry/backoff or resumable-download framework. Excel and later processing are in-memory, not a streaming out-of-core ETL.

## Cleaning and identity

- Exact duplicates across eight source fields are removed before type/sign normalization. Repeated identical scans can be legitimate. Cross-sheet repeats are also removed; source coordinates of later copies are not retained in an audit ledger.
- Line identity is not source-issued. The line hash uses JSON-framed typed representations (text and numeric cells remain distinct) of retained source business fields before normalization, so distinct source lines can remain distinct even when cleaned analytical values converge. Hash stability is not guaranteed across differently parsed/formatted CSV and Excel representations. There is no cross-format canonical source-identity contract.
- Nonpositive unit prices and zero/non-finite quantities are quarantined. Some such records could represent adjustments requiring a business-specific policy rather than blanket exclusion. Rejection reasons are generic, not field-level codes.
- Missing/blank customer IDs become `UNKNOWN`; their revenue stays in totals, but their purchasing histories cannot enter customer analysis. Identified-customer retention may not represent everyone. Blank countries become `Unknown`, but country aliases and product-code semantics are not comprehensively standardized.
- CSV ingestion explicitly preserves invoice/product/customer identifiers as strings. Excel numeric identifier cells can still lose display-only leading zeros; store such cells as text. Exact source column names are required; aliases are not auto-mapped. Timestamps are timezone-naive, with no documented source timezone conversion.
- Product description is a deterministic representative per code, not a time-varying dimension. Hash-based keys are stable technical identifiers, not anonymization. Detailed local data should not be published.

## Financial meaning

- Revenue is interpreted as GBP signed quantity times unit price, rounded per line to four decimals. Python calculations use floating point; PostgreSQL numeric storage does not undo prior binary rounding. This is not exact decimal ledger arithmetic or an external audited reconciliation.
- Positive-line gross is not gross profit. Costs, inventory, tax treatment, shipping allocation, margin, campaigns, and customer lifetime value are unavailable or unmodeled. Non-merchandise product codes are retained unless invalid under the general rules.
- Cancellation prefix and negative quantity are related but distinct signals. Cancellation quantity is forced negative; no reliable original-sale/return matching or return-reason analysis is supplied. Amount-return ratios are not order-return probabilities.
- Positive-order AOV and net-per-document intentionally differ. Distinct orders/customers and ratios are non-additive across slices. Mixed or reused invoice identifiers in custom data can undermine document counting.

## Customer analytics

- RFM uses known **positive purchases**, not net customer profitability. Recency is relative to the observed data end, not the present calendar. The ordered rule thresholds are unvalidated heuristics, not learned churn labels.
- Python elapsed-day recency can differ by one day from SQL calendar-date recency. The distinction is disclosed; exact equality should not be assumed.
- Clustering uses a fixed small cluster-count policy on standardized log-RFM. Both algorithms fit all eligible customers; only silhouette evaluation is sampled (at most 2,000 rows). Agglomerative fitting can become costly as customer counts grow. No stability study, causal test, or downstream targeting uplift is established.
- Cluster labels are arbitrary and not comparable as numbered business categories across refreshes. Small/degenerate inputs may not support clustering or meaningful silhouette estimation. If the reproducible uniform score sample misses a rare cluster, silhouette is explicitly null with a reason; valid fitted cluster labels remain available.
- Cohorts are first **observed** purchases. Prior customer history is left-censored. Unknown customers are excluded; last-month purchase retention can be understated by partial collection. Future unobserved periods must not be labeled zero retention. Purchase retention is not subscription churn.

## Forecasting

- The model is global across all cleaned transactions/countries. Dashboard filters do not retrain or localize it. Forecast dates follow the historical dataset, not today.
- Model selection uses one chronological validation block and one final test block, default 28 days each. This avoids selecting by test error, but does not provide rolling-origin robustness or statistical significance. The baseline can win, including on real data.
- Candidates are weekly seasonal naive and additive damped weekly Holt–Winters. There are no annual seasonal terms, holidays, promotion/weather regressors, or causal demand drivers.
- Zero-filled missing dates, incomplete final days, extreme invoices, and returns affect fit. There is no robust-outlier treatment, nonnegative constraint, or source-completeness correction. Negative net forecasts may occur.
- No prediction intervals or calibrated uncertainty are produced. MAE/RMSE/WAPE are point-error summaries, not confidence statements. WAPE is unavailable for a zero absolute-actual denominator. Insufficient history produces an unavailable status, not synthetic predictions.

## Storage, operations, and security

- PostgreSQL loading is full snapshot replacement scoped to five `retailpulse` tables, not incremental CDC or SCD history. It requires a dedicated database/schema and can overwrite an existing snapshot.
- The transaction/advisory lock and ordered `DELETE`/COPY protect database replacement, including established repeatable-read snapshots. DELETE retains dead tuples until vacuum and costs more than TRUNCATE. READ COMMITTED queries made at different times can legitimately see different committed generations.
- Local runs build in private sibling staging directories and promote only after successful computation/database loading. Publication errors trigger rollback; cooperating writers use exclusive leases. Data and reports are separate directory renames, not one distributed transaction with PostgreSQL. A database commit can succeed before filesystem publication fails. Power loss/process termination during rename and rollback failure require operator recovery; stale leases/backups are not automatically discarded.
- Version-2 manifests contain artifact hashes; dashboard readers verify the exact bytes parsed, preventing a refresh from silently mixing manifest/data generations. Hashes detect accidental mismatch, not malicious modification by someone who can rewrite both files and manifest. Legacy manifests have row/revenue checks only and should be regenerated.
- Streamlit consumes local artifacts rather than live warehouse queries. The project does not implement scheduled refresh, a REST API, distributed orchestration, production authentication, row-level security, secrets rotation, backups, or service-level objectives.
- Compose is local development configuration with a development password and loopback ports. Changing the password variable does not automatically rewrite an existing database volume's stored credentials. Development configuration is not a production security review.
- Dependency ranges in `pyproject.toml` do not by themselves reproduce an exact installed environment. Record the actual environment/lock artifact used when making reproducibility claims. There is no demonstrated scale benchmark merely because a runtime field exists.

## Power BI, UI, and evidence boundaries

- Five star CSVs and manual DAX/import instructions are provided; no generated/tested PBIX, service deployment, or refresh gateway is claimed. Power BI Desktop was not installed in the delivery environment, so DAX and report construction require manual validation on a machine with Desktop. RFM labels, forecast outputs, and rejection counts are not fields in the five-table base model.
- Import bigint keys as Text before any floating-point coercion; already-lost precision cannot be repaired by changing the display format. Mark an expanded contiguous date table, not an unexamined observed-only export.
- Python KPI empty-denominator behavior can be zero, while SQL/DAX use NULL/blank. Measures are semantically documented rather than claimed identical in every no-data state.
- AppTest and automated tests are not comprehensive visual, accessibility, security, or business-oracle audits. PostgreSQL tests skip without an isolated database URL and replace the target snapshot when enabled. SQL smoke execution is not proof of all query answers.
- A screenshot link/configuration file does not prove a capture, live app, Docker build, or remote CI pass. Actual screenshots must be source-labeled and non-identifying; actual measured results belong in the verification report. No business revenue improvement, forecast superiority, or completed cloud deployment is implied.

## Prioritized extensions

1. Canonical source/line identity, richer quarantine reasons, explicit decimal arithmetic, and sensitivity analysis for duplicate/adjustment policies.
2. Immutable versioned run directories with validated atomic promotion, input fingerprints for custom files, migrations, backups, and least-privilege warehouse credentials.
3. Rolling-origin forecasts with partial-day policies, interval calibration, and point-in-time covariates; additional cluster stability and segment outcome analysis.
4. A manually validated Power BI report and semantic tests against Python/SQL, accessible UI review, and non-identifying source-labeled screenshots.
5. Only after measurement: incremental ingestion, columnar/SQL pushdown, scheduling, monitored refresh, and production deployment controls.
