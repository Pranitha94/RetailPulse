# Interview preparation

Use this as a technical walkthrough, not a script for overstating delivery. Open [verification](../reports/VERIFICATION.md), [resume bullets](../RESUME_BULLETS.md), and the selected run's aggregate metrics before giving numbers. Separate **implemented**, **executed**, **measured**, and **planned**.

## A concise project explanation

> RetailPulse turns historical retail invoice lines into a reproducible analytics snapshot. I made returns, cancellation signs, unknown customers, and order denominators explicit, then exported a five-table star model for PostgreSQL and Power BI. The same cleaned data supports RFM segmentation, a clustering comparison, and a global revenue forecast with chronological validation and a final holdout. A seven-page Streamlit app explores the generated local artifacts. I distinguish the offline synthetic demo from real UCI runs and report only measurements backed by run evidence.

Do not say you deployed production infrastructure, created a PBIX, achieved a forecast uplift, passed remote CI, or processed the full source unless the corresponding artifact/result is actually present and verified.

## Data and financial decisions

### 1. Why this source, and how do you establish provenance?

It provides historical invoice lines suitable for revenue, customer, product, and country analysis. The official attribution/license and historical window are in [DATA_SOURCE.md](DATA_SOURCE.md). UCI mode records the measured downloaded archive SHA-256 and size; sample mode records its seed. The manifest binds a processed folder to run metrics. A measured hash supports reproducibility of local bytes, not a cryptographic guarantee that the upstream publisher signed them. Custom-file mode currently lacks a file hash.

### 2. Why not drop every row with a missing customer?

That would discard valid revenue and bias sales totals toward identified customers. I keep those rows using `UNKNOWN`, but exclude them from RFM, cohorts, and repeat-customer denominators. Customer counts and purchasing-customer counts are separate metrics. The trade-off is that observed retention describes only identifiable purchasers, not the entire business.

### 3. How do cancellations avoid becoming positive revenue?

The cancellation flag is invoice-prefix based. A cancellation's quantity becomes `-abs(quantity)`, so already-negative quantities stay negative and anomalous positive cancellation quantities are corrected and counted. Revenue is signed quantity times positive price. Negative non-cancellation quantities remain returns. I do not subtract a cancellation measure again from net revenue, and I cannot link every return to an original purchase from the available fields.

### 4. What does AOV mean here?

Positive-order AOV is positive-line gross divided by distinct invoices having positive revenue. Net-per-document is signed net divided by **all** distinct invoice documents, including cancellations. They answer different questions. Counting lines instead of invoices, or dividing net by a positive-only denominator without naming that hybrid, would be misleading. Distinct invoice counts are not additive across product/country slices.

### 5. How did you handle duplicates and bad rows?

Exact duplicates across the eight source business fields are removed before coercion, keeping the first occurrence. Invalid timestamps/business keys, nonpositive prices, and zero/non-finite quantities go to local quarantine. Nullable string conversion makes mixed-type rejected metadata serializable. Row counts reconcile across duplicate, quarantine, and clean outputs. The policy is deterministic, but identical scans can be genuine purchases; it is not a universal truth about the retailer. Cross-format source-identity consistency and generic rather than field-specific rejection reasons are known limitations.

### 6. Why not report profit or inventory recommendations?

There are no trustworthy cost, margin, stock, replenishment, campaign-assignment, or return-reason fields. Net revenue is not profit, positive RFM spend is not lifetime value, and a low-selling country is not proof of market opportunity. Recommendations are investigation hypotheses, not measured business impact.

## Warehouse and application design

### 7. What is the fact grain, and why a star schema?

One retained cleaned invoice line is one fact row. Date/customer/product/country are dimensions; invoice stays a degenerate identifier. This makes additive money measures and dimension filters explicit and produces the same relationships for PostgreSQL and Power BI. It is not an order-header model or a dimensional history warehouse. See the [ER diagram](ARCHITECTURE.md).

### 8. Why deterministic hash-derived keys?

They remain stable when input ordering changes and do not require a shared sequence allocator for exports. The three non-date dimension keys are truncated SHA-256-derived integers with collision checks during dimension construction. The line key is a full digest of a JSON array of typed representations of the eight retained source business fields, before normalization; JSON framing prevents ambiguous delimiter concatenation and source hashing preserves lines whose cleaned values converge. Trade-offs include collision risk, no reversible lineage inside the key, parsing-dependent cross-format identities, and unsafe automatic numeric coercion by CSV consumers. In Power BI I import bigint identifiers as **Text on both sides**. CSV input identifiers are also explicitly strings; Excel numeric display formats require separate care. Hashes do not anonymize source identifiers.

### 9. Is the load idempotent, and is it incremental?

Repeated loads of the same snapshot should yield the same keys and totals; the integration test loads the same synthetic tables twice. The implementation is **full replacement**, not incremental upsert or CDC. A PostgreSQL transaction and advisory lock serialize replacement and protect rollback. Ordered DELETE preserves established repeatable-read snapshots; dead tuples require vacuum. Files are not atomically published with the database; operational atomicity is narrower than the database transaction.

### 10. How is the date dimension different from the forecast calendar?

The exported dimension contains observed accepted dates only. Forecasting fills absent calendar days with zero. For Power BI classic time intelligence, the manual guide expands the dimension into a contiguous calendar and marks its date column. Calendar completion does not prove that missing transactions were genuinely zero. Boundary months/years may remain incomplete.

### 11. Does the dashboard query PostgreSQL?

No. `app.py` launches a Streamlit file-based consumer, configured by `RETAILPULSE_DATA_DIR`. PostgreSQL supports a warehouse/SQL path; Power BI imports the five CSVs. This simplifies an offline demonstration and keeps the UI independent of database availability, but it is not a live warehouse reporting architecture or automatic refresh service.

### 12. What does “Power BI ready” actually deliver?

Five correctly related CSVs, data-type/key guidance, a calendar completion procedure, DAX measures, and manual report-building steps. There is no fabricated PBIX. RFM labels and forecast results are not secretly embedded in the star fact: adding them would be a separate model extension. Consecutive-month purchaser retention in the guide is explicitly different from acquisition-cohort retention.

## Customer analytics

### 13. Why positive-purchase RFM instead of net spend?

The model describes purchase engagement: recency since a positive purchase, distinct positive purchase invoices, and positive spend. That avoids treating return documents as new shopping visits and makes log transforms well-defined. It also omits return-adjusted customer economics. RFM uses a data-relative reference date, not today's date; the historical dataset should not make every customer appear dormant because years have passed.

### 14. Are “Champions” and “At risk” learned labels?

No. They are ordered heuristics: recent frequent customers, then customers with recency >90 days, then one-time purchasers, then other active customers. A stale one-time purchaser is classified “At risk” because of rule order. These thresholds are interpretable defaults, not optimized churn predictions or evidence that an offer will change behavior. Intraday elapsed-day Python recency can differ by one day from the SQL calendar-date calculation.

### 15. Why compare KMeans and agglomerative clustering?

They impose different grouping assumptions on the same standardized `log1p` RFM features. KMeans uses a fixed seed and multiple initializations; agglomerative clustering provides a hierarchical alternative. The code uses up to four clusters subject to available distinct feature vectors. Both fit eligible customers; silhouette scoring samples at most 2,000 rows. Cluster labels are arbitrary IDs, not business segments, and silhouette is geometric separation rather than commercial success. Small or degenerate inputs may have no usable clusters.

### 16. What does the cohort table measure?

A cohort is the first **observed** positive purchase month for a known customer. For each cohort and observed month offset, retention is active positive purchasers divided by the fixed cohort size. Zero-activity periods extend through the full accepted transaction observation window, even if the final months contain only returns or unknown-customer activity; future unobserved periods are omitted. Left-truncated history, unknown customers, incomplete last months, and purchase frequency all constrain interpretation. It is purchase retention, not subscription renewal or confirmed churn.

## Forecasting and evaluation

### 17. How did you avoid test leakage?

The daily series is chronologically partitioned into training, a default 28-day validation block, and a final 28-day test block. Each candidate is fitted only on earlier data. The winner is selected by validation MAE; both models are refitted on train+validation for test evaluation, and the chosen model is separately refitted on all observed history for the future forecast. I do not change selection based on whichever model happens to win the final test.

### 18. Why this baseline and Statsmodels model?

The seasonal-naive baseline repeats the final seven training days, offering a transparent weekly benchmark. Additive, damped Holt–Winters adds trend and weekly seasonality while allowing signed net-revenue observations. Scaling the training series supports numerical stability without borrowing future values. This is a deliberately small candidate set, not an exhaustive search or an assertion that a more complex model is better. The baseline is allowed to win.

### 19. Why MAE, RMSE, and WAPE rather than MAPE?

MAE gives typical absolute error in GBP; RMSE highlights large misses. WAPE uses `sum(abs(actual - predicted)) / sum(abs(actual))`, so signed net values do not cancel in the denominator. It is unavailable when that denominator is zero. Daily zeros make per-row percentage errors problematic. Metrics belong to a dated final holdout; neither training fit nor a visually smooth line is evidence of generalization.

### 20. Is the forecast current, scoped, or probabilistic?

It is a **global historical** model across all countries and cleaned lines. Future dates start after the historical source ends, not after today's date. It is not retrained when a dashboard country/date filter changes. There are no prediction intervals, holiday regressors, annual seasonal component, or nonnegative constraint; negative net-revenue forecasts are possible. If history is insufficient, the CLI reports forecast unavailability rather than inventing results.

### 21. What would a stronger forecasting study do?

Use multiple rolling-origin evaluations, explicitly handle partial last days, compare missing-day treatments, evaluate residuals and intervals, and add calendar/promotion covariates only with point-in-time availability. Segment forecasts need separate scope-specific validation and reconciliation to a total. A different held-out window can reverse the winner; one final block does not establish permanent superiority.

## Verification and next steps

### 22. What evidence can you defend?

Behavioral tests cover the implemented pipeline paths; PostgreSQL integration is conditional on an isolated URL. Streamlit AppTest exercises UI behavior but is not equivalent to human visual/accessibility review. Run reports contain source labels, quality counts, aggregates, cluster metrics, and actual held-out errors where available. State current test counts, full-data totals, runtime, screenshots, Docker execution, and CI status **only from their recorded evidence**, not from this guide. A passing SQL execution smoke test is not a proof of every analytical answer.

### 23. What would you change for production?

Priorities: versioned data contracts and quality thresholds; stronger source/normalization keys; decimal monetary arithmetic; immutable run directories plus atomic promotion; schema migrations; incremental history/SCD handling; least-privilege credentials and secrets management; scheduling/observability; performance profiling; point-in-time evaluation; and deployment authentication/authorization. The current Docker development setup and local file outputs do not supply these automatically.

### 24. How would you demonstrate it live?

Start with the clearly labeled offline sample; show source provenance, reconciliation, a return/cancellation example without customer details, and the two AOV definitions. Walk the dashboard, explain that forecast scope is global, and open final-test metrics rather than claiming a preset uplift. Show one SQL query and the five-table ER diagram. If full UCI results are available, switch to that processed directory and cite its measured aggregates. Finish with a real limitation and a concrete next verification experiment.

## Honest resume template

“Built a reproducible retail analytics pipeline with explicit returns handling, a five-table PostgreSQL/Power BI star schema, customer segmentation, and chronologically evaluated revenue forecasting.”

Add a data volume, measured error, test count, or runtime **only after copying it from verified evidence and labeling the data mode**. Do not convert an analytical recommendation into a claimed percentage improvement in business revenue.

## Audit, security and engineering follow-up questions

### 25. How do you stop a product label from becoming a spreadsheet formula?

CSV quoting alone does not stop a cell such as =1+1 from being evaluated by spreadsheet software. Dashboard downloads prefix formula-like text with an apostrophe and quote fields, while real negative numeric measures remain numbers. The source DataFrame and warehouse identifiers are not changed. This protects the initial import, not every spreadsheet save/reopen workflow.

### 26. Does a dependency advisory prove this dashboard was exploited?

No. It proves an installed version is affected under the advisory conditions. Exploitability also depends on whether the application reaches the vulnerable function with attacker-controlled input. The audit records that distinction, checks upstream affected/fixed versions, upgrades the compatible dependency chain, and reruns the scanner and functional tests. It does not claim a successful exploit that was never executed.

### 27. Why can a security update require a Python and Streamlit update together?

Dependencies have compatibility constraints. Patched Pillow 13 requires Python 3.11 or newer, while the older Streamlit pin excludes Pillow 13. Streamlit 1.67 permits the patched major version. Updating only one package with --no-deps could leave an inconsistent environment; supported Python, package metadata, the lock, pip check, and actual UI tests must agree.

### 28. Why is a PostgreSQL rollback not enough to protect a whole pipeline run?

A database transaction cannot undo a Parquet or CSV file already overwritten on disk. Published files need their own staging and failure-recovery policy, tested by injecting a failure after preparation. Even with protected files and a transactional database loader, they are not a distributed transaction across both stores. A credible design states that boundary instead of calling the whole system perfectly atomic.

### 29. Why test a fresh container instead of only checking its health URL?

The health URL can say the Streamlit server is alive even when the application cannot load data. A populated volume can also hide broken first-run sample generation. Start with no snapshot, open the actual dashboard, confirm the sample is generated once, navigate the pages, and then verify that rerunning does not replace the sample unnecessarily.

### 30. How would you prove a clone is reproducible?

Clone the actual repository into an isolated directory, create a fresh supported interpreter environment, execute the README installation commands, run pip check, and generate the offline sample without copying local data. Then run the tests and application journeys. Record the commit and commands; reusing an existing environment is not the same evidence.

### 31. Are stored metrics and screenshots automatically fabricated because they are static?

No. A saved evaluation result is legitimate when its input, method, source label and execution evidence are traceable. The audit should independently recompute errors from the saved actual/predicted values and compare important totals against data. A dashboard must not substitute those historical numbers for recalculation after filters. An unsupported number should be removed or clearly marked unverified.

### 32. Why are there no REST API endpoints or API tests?

The delivered interface is Streamlit, backed by Python functions and batch artifacts rather than a separate REST service. Tests should exercise those actual interfaces: cleaning and analytics functions, the CLI, PostgreSQL integration, and UI interactions. Adding a nonfunctional API scaffold merely to claim API experience would make the portfolio less credible.

### 33. What is the difference between AppTest and an actual browser journey?

AppTest executes the Streamlit application and can inspect widget state, tables and exceptions. A real browser additionally exercises the rendered frontend, navigation, keyboard interactions, download handling and layout. They complement one another. Neither alone proves accessibility, every browser version, high concurrency or production reliability.

### 34. How should you explain the reported processing times?

Explain exactly which stages were timed and the environment used. A run reusing parsed source data excludes Excel-reading cost and must not be advertised as a cold-load speedup. A single laptop observation is not an SLA or proof that performance generalizes to a much larger retailer. Sample mode is the practical offline demonstration path. The CLI metrics field measures compute/export work before optional PostgreSQL loading and local publication; separately timed audit jobs identify their full wall-time boundaries.

### 35. What should a hiring manager ask you to change live?

Ask for a small extension such as a reconciled monthly returns chart or a test for an empty customer selection. The developer should explain the intended denominator, write a failing test, implement the smallest correct change, and interpret the result. That exercise tests understanding better than memorizing screenshots. This repository audit cannot independently establish who authored the original work.

### 36. Why not add microservices, a feature store and streaming immediately?

The project is a local batch analytics portfolio application. Those systems introduce deployment, operational and testing costs without solving the current dataset task. Prefer clear modules, explicit metric definitions, reproducible artifacts and failure-tested boundaries. Introduce more infrastructure only after a measured requirement such as concurrent tenants or genuinely incremental data justifies it.
