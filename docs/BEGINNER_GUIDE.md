# RetailPulse explained for a beginner

RetailPulse turns invoice lines into understandable retail summaries and a small forecasting experiment. Think of it as a careful assembly line: collect records, check them, calculate agreed measures, save organized results, and show those results in a dashboard. It is a local portfolio application, not a production sales system.

## 1. Repository and configuration

`src/retailpulse/` contains the reusable Python code. `app.py` starts the dashboard. `sql/analytics/` holds SQL analyses, `tests/` checks behavior, and `docs/` explains decisions. The command line reads configuration such as a database URL from the environment or a local `.env` file. `.env.example` contains development examples, not production credentials. Real credentials must not be committed or printed.

The supported environment and installation commands are in README. Use the same Python interpreter to install and run the project; otherwise packages may be installed into the wrong environment. Dependency security fixes can require upgrading Python as well as a library.

## 2. Data source and offline sample

The real source is the historical **UCI Online Retail II** workbook, with its separately documented license and attribution. It contains invoice, product, description, quantity, invoice date, price, customer identity and country fields. It does **not** supply profit, cost, inventory or a confirmed churn label.

Sample mode generates a small, seeded **synthetic** dataset without downloading the workbook. A seed makes the example repeatable; it does not make the sample real retailer data. Every demonstration should state which mode is being shown.

## 3. Download and ingestion — `etl.py`

The downloader streams the archive rather than reading the entire HTTP response into memory at once. A measured SHA-256 records the archive bytes used. A hash lets us detect changed bytes; it is not, by itself, proof of authenticity or a signed upstream guarantee.

The Excel loader reads all workbook sheets and keeps sheet information. The CSV loader treats identifier columns as text so leading zeroes are not accidentally removed. Reading a large Excel workbook is still an in-memory operation; streaming the download does not mean every later stage is streamed.

## 4. Cleaning and quarantine — `etl.clean`

Cleaning checks required columns, removes exact business duplicates, parses dates, validates numbers and identifies cancellations/returns. Invalid rows go to a local quarantine artifact with a reason instead of disappearing silently. Accepted rows plus removed duplicates plus quarantined rows must account for the original input count.

A missing customer identity is different from a missing price. An anonymous transaction can still contribute valid revenue, so it is kept under an unknown identity. It cannot reliably enter customer-level retention or segmentation. Nonfinite line amounts and unrepresentable aggregate totals must not become published financial results.

Invoice dates are interpreted under the documented timezone-naive input contract. The source does not justify inventing a timezone. Mixed valid date and date-time formats must not cause an otherwise valid return to be discarded.

## 5. Revenue, returns and cancellations

Line revenue is signed quantity multiplied by unit price, rounded to the documented line precision. Positive-line gross is the sum of positive amounts. Returns value is the positive magnitude of negative amounts. Net revenue includes those negative amounts already, so subtracting cancellations again would double count them.

An invoice beginning with `C` is treated as a cancellation and its quantity becomes negative once. A negative-quantity row can also be a return without that prefix. The source does not reliably link every returned line to its original purchase, so a period's returns-to-gross ratio is not a same-order refund probability.

## 6. Stable line identifiers

A fact table needs an identifier for each retained line. The project hashes JSON-framed source business fields before sign normalization. Doing it before normalization prevents distinct retained positive/negative cancellation source lines from collapsing just because their cleaned values become equal. The hash records source cell types too: numeric `10` and text `"10"` must not collide. Numeric identifier cells can be canonicalized without rewriting literal text such as `001.0`. It is an engineered identifier, not an invoice-line ID supplied by the retailer.

## 7. Pipeline orchestration — `cli.py`

The CLI connects the steps: ingest, clean, analyze customers, forecast, build star tables, export artifacts and optionally load PostgreSQL. It also writes source labels, quality results, model errors and a manifest describing the snapshot.

Running the same input again should not append a second copy of its transactions. Error handling must also protect the previous usable snapshot: a failed database or model stage must not leave old labels beside new data. The `snapshots.py` helper builds in temporary sibling directories, uses a writer lease and rolls back ordinary publication errors. Version-2 manifests contain artifact hashes; the dashboard checks the exact bytes it parses rather than trusting a stale label. Database transactions and filesystem publication remain separate concerns; consult the audit for power-loss, legacy-snapshot and cross-store boundaries.

## 8. Parquet, CSV and the manifest

Parquet stores typed data efficiently for Python. CSV is useful for exchanging tables with other tools. The manifest says which source and metrics belong to a generated snapshot. A data file without the matching manifest can mislead a reader, which is why snapshot consistency matters.

Detailed transaction/customer artifacts stay local. Public evidence should normally contain aggregate results and clearly labeled screenshots, not customer-level records.

## 9. PostgreSQL star schema — `warehouse.py`

`fact_sales` stores accepted invoice **lines**, not one row per invoice. Its four dimensions describe date, customer, product and country. A foreign key makes each fact refer to an existing dimension member. This arrangement makes business queries easier to understand than repeatedly joining raw spreadsheets.

Customer/product/country surrogate keys are deterministic hash-derived integers. They are identifiers, not quantities. Power BI import should preserve their exact text representation rather than round them through floating-point numbers. The date export contains observed transaction dates; the Power BI guide explains how to create a complete calendar.

## 10. Database loading and idempotence

The loader replaces a complete dedicated snapshot within a PostgreSQL transaction. If the transaction fails, the previous database snapshot should remain. A transaction-level advisory lock serializes cooperating database loaders. This is a full refresh, not incremental change-data capture or an append/upsert history system.

Integration tests deliberately replace data. They must use an isolated test database, never a valuable retailer or preserved demonstration database. PostgreSQL transaction safety does not magically create a distributed transaction covering every CSV and Parquet file.

## 11. SQL business analytics

The SQL collection calculates revenue, order value, growth, repeat purchasing, cohorts, RFM, rankings and return/cancellation summaries. Joins connect facts to descriptions. CTEs name intermediate steps. Window functions such as `LAG` compare periods without manually pairing rows in a spreadsheet.

The denominator matters as much as the query syntax. Positive-order AOV uses positive purchase invoices; net per document includes cancellation documents. Distinct invoices and customers are not additive across product/country groups. Summing their subgroup counts can count the same document or customer more than once.

## 12. RFM and segmentation — `analytics.py`

RFM means **Recency**, **Frequency** and **Monetary** value: how recently someone purchased, how many distinct positive invoices they have, and their positive-purchase spend. It uses known positive purchasers. Monetary is gross purchasing spend, not profit or verified lifetime value.

Labels such as Champions and At risk come from ordered business rules. They are not labels learned from confirmed churn outcomes. KMeans and agglomerative clustering are a separate comparison using log-transformed, standardized RFM values. Log transformation reduces large-spender skew; standardization keeps one feature's units from dominating distance.

Silhouette measures internal separation of the resulting clusters. It is not customer-classification accuracy or evidence that a marketing campaign will increase sales. Agglomerative clustering can require much more memory as the customer population grows.

## 13. Cohort retention

A cohort groups known customers by their first **observed** positive purchase month. Retention is the fraction of that original group with positive purchasing activity in a later observable month. A zero means no observed positive purchase; a future unobserved period should not be presented as zero.

Late returns and anonymous activity can establish that the source observation window continued even when known customers stopped purchasing. First observed purchase is not necessarily first-ever purchase. Filtering history can also change the apparent acquisition month, so selected-scope and full-history analyses must be labeled honestly.

## 14. Forecasting — `forecast.py`

The project aggregates signed revenue into a daily series and fills missing calendar dates with zero under an explicit assumption. It compares a weekly seasonal-naive baseline with additive damped Holt–Winters. The baseline repeats the last observed week; Holt–Winters estimates level, trend and weekly seasonality.

Training comes first in time, validation comes next to choose a model, and an untouched final test measures the choice. Choosing the winner using that final test would leak evaluation information into selection. The final forecast continues after the historical dataset, not after today's date.

MAE is average absolute daily error in GBP. RMSE gives larger misses more influence. WAPE compares total absolute error with total absolute actual revenue, with an explicit zero-denominator policy. A complex model can lose to the baseline; reporting that negative result is better engineering than inventing an improvement. No prediction interval is claimed.

## 15. Streamlit and Plotly dashboard

The seven pages are Executive overview, Sales, Customers, Products, Geography, Forecast and Data quality. Pandas prepares chart tables; Plotly renders interactive charts; Streamlit manages the page and widgets. The dashboard reads generated artifacts rather than querying PostgreSQL live.

Date/country filters change selected-scope revenue and customer analysis. The precomputed forecast is explicitly global, and the complete pipeline quality reconciliation is global too. A filtered screen must not pretend that a new country-specific forecast was trained. Caching improves repeated reads but must invalidate when the snapshot changes.

## 16. Download safety and Power BI

Dashboard downloads contain aggregates and reject known record-level identifier columns. Formula-like text is hardened for initial spreadsheet import; negative numeric measures remain numbers. Spreadsheet save/reopen behavior can remove escapes, so this is not a universal guarantee.

Power BI star CSVs preserve literal source identifiers for typed import. Import them directly using the guide rather than opening and resaving them in Excel. The project supplies relationships, calendar instructions and DAX proposals. A guide or CSV export is not a PBIX or evidence that the DAX was executed in Power BI Desktop.

## 17. Docker, tests and CI

Docker packages a supported Python application environment; Compose adds a dedicated PostgreSQL service and persistent volumes. Loopback host bindings are intended for a local demo. A health endpoint proves that the server responds, not that every page or first-run data path works.

Pytest checks functions, the CLI, Streamlit behavior and real PostgreSQL integration. Browser journeys additionally check the rendered application and downloads. GitHub Actions repeats the configured checks on a clean runner. Tests, dependency scanning and a fresh clone are complementary evidence; none alone proves production readiness.

## 18. What a professional should still question

Ask whether source coverage is complete, whether duplicates are genuine repeated scans, whether a boundary day is partial, whether missing calendar days mean no trading, and whether a model generalizes beyond one holdout. Ask about authentication, backups, migrations, monitoring, concurrency and recovery before putting real private customer data on a public server.

Use [AUDIT_REPORT.md](../AUDIT_REPORT.md) for the current evidence and unresolved limitations. Read the implementation and explain a small change live; memorizing these answers does not establish engineering competence or authorship.
