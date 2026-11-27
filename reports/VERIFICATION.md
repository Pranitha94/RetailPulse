# Historical RetailPulse delivery verification

> These November 26 checks apply to the exact older revisions named below. The later comprehensive audit found defects missed by that suite. Current corrective acceptance is in [AUDIT_REPORT.md](../AUDIT_REPORT.md) and `AUDIT_RESULTS.json`; do not treat the historical approval as approval of changed code.

Verification date: **November 26, 2026**. Native reference: Windows, project-local Python 3.10 environment. Container reference: Python 3.11, PostgreSQL 16. This is execution evidence, not a claim of production deployment.

> **Completed:** corrected implementation accepted, independent corrective review approved, source published to `Pranitha94/RetailPulse`, and GitHub Actions succeeded on implementation commit `3268cde153e50d3fb448eae51e7dbde43702291b`. Actual remote logs report **73 passed in 19.02s**, no skips. A documentation-only follow-up reuses the unchanged approved implementation hashes rather than rerunning tests.

## Acceptance status

| Area | Observed result |
|---|---|
| Native integrated tests | **73 passed**, 0 failures, 0 errors, 0 skipped; terminal runner reported **141.49 seconds**. |
| Static checks | `python -m ruff check src tests app.py` → **All checks passed!** |
| Full UCI pipeline | Completed the real downloaded workbook, both sheets, analytics, forecasting, exports, reports, and PostgreSQL load. |
| PostgreSQL readback | **1,027,017 fact rows**, all line IDs unique; exact SQL net **19013462.698 GBP**. |
| SQL analytics | All **10** query files executed against full historical data; monthly net results matched Pandas within **0.0001 GBP**. |
| Power BI fact export | CSV row count, unique line IDs and revenue reconciled to cleaned data: **1,027,017 rows**. |
| Source and quarantine | Archive SHA-256 independently matched provenance; saved quarantine Parquet contains **6,019** rejected rows. |
| Dashboard screenshots | Six actual captures: executive, customers/cohorts and forecast, separately for synthetic sample and full UCI data; inspected after stable rendering. |
| Docker application | Pinned dependency installation and image build succeeded; running container read back **healthy**, HTTP health endpoint returned **ok**. Containerized sample CLI and PostgreSQL load completed successfully. A genuinely empty, non-editable container resolved its root to **/app**, automatically generated its configured sample without a preseed step, rendered **all seven pages with charts**, and preserved the generated sample timestamp on rerun. The running Compose app also authenticated using its original configured database URL. |
| Independent source review | **Approved**: all 11 corrective files reviewed, all 34 current canonical source hashes verified; prior coverage carried forward only for 23 unchanged files. No remaining security or logic blockers. |
| GitHub / remote CI | **Published and verified**: implementation SHA `3268cde153e50d3fb448eae51e7dbde43702291b`; run **45857823074** completed **successfully**. Lint, all 73 tests, synthetic sample/PostgreSQL load and artifact upload passed. See [CI_RESULT.json](CI_RESULT.json). |
| Power BI Desktop / PBIX | Desktop not installed. Five CSVs, relationships, DAX and manual report guide supplied; no PBIX or executed DAX claim. |

## Native commands exercised

Run from the repository root with the project interpreter. Supply `RETAILPULSE_DATABASE_URL` through your environment rather than pasting real credentials into command history or the repository.

```bash
.venv/Scripts/python.exe -m pytest -q --junitxml=.local/final-junit.xml
.venv/Scripts/python.exe -m ruff check src tests app.py
.venv/Scripts/python.exe -m retailpulse.cli run --mode uci --output data/processed/uci --reports reports/uci --postgres
```

The integrated test run used the dedicated **retailpulse_test** database. The full UCI warehouse used **retailpulse**. Tests deliberately replace snapshots and must never be pointed at a valuable production warehouse. Raw JUnit is kept local because it contains machine metadata; the published test totals were parsed from that report.

The original cold full run measured **1164.214 seconds** while other development work was active. Corrected revalidation reused every row of the unchanged official workbook from a hash-verified, local-only parsed cache: Excel parsing took **284.063 seconds** and corrected pipeline stages took **300.461 seconds excluding that parse**. No source rows were sampled or synthesized. These are separate observed stages, not a cold-load benchmark or a general laptop performance guarantee. See [CORRECTED_FULL_RUN.json](CORRECTED_FULL_RUN.json).

## Data reconciliation

- Raw: **1,067,371** lines.
- Exact business duplicates removed: **34,335**.
- Invalid lines quarantined: **6,019**.
- Accepted: **1,027,017**.
- Accepted lines without customer identity: **229,202**; their revenue remains included.
- Positive-line gross: **£20,476,260.448**; negative-line magnitude: **£1,462,797.750**; net: **£19,013,462.698**.
- Dimensions: customer **5,940** including the UNKNOWN member; product **4,931**; country **43**; observed date **604**. The date dimension is not a contiguous Power BI calendar until expanded as documented.

Complete query result cardinalities and reconciliation checks: [UCI_VALIDATION.json](UCI_VALIDATION.json). Aggregate source, financial, clustering and forecasting results: [MEASURED_RESULTS.json](MEASURED_RESULTS.json). Business interpretation: [BUSINESS_INSIGHTS.md](BUSINESS_INSIGHTS.md).

## Forecast result — no improvement claim

Training, validation and final test are chronological and distinct. Validation MAE selected Holt–Winters. On the untouched final test:

| Model | MAE (GBP/day) | RMSE (GBP/day) | WAPE |
|---|---:|---:|---:|
| Seasonal naive | 10,880.10 | 14,453.91 | 22.77% |
| Holt–Winters | 13,590.86 | 18,115.20 | 28.44% |

The selected model's final-test MAE was **24.91% worse** than the baseline. This negative result is preserved. There is no fabricated improvement, prediction interval or current-year forecast. The historical continuation runs December 10, 2011–January 8, 2012.

## Docker: failures encountered and verified recovery

1. The initial application build could not resolve Docker Hub. A direct pull retry succeeded; the application then built with the pinned environment.
2. Default host port **8501** was already occupied. The existing application was not stopped. The demo was started using the same Compose service on loopback **8505**:

```bash
docker compose up -d db
docker compose build app
docker compose run -d --no-deps -p 127.0.0.1:8505:8501 --name retailpulse-demo app
docker inspect retailpulse-demo --format '{{.State.Status}} {{.State.Health.Status}}'
```

The final readback was **running healthy** and `http://127.0.0.1:8505/_stcore/health` returned **ok**. The containerized sample pipeline loaded the dedicated test database and reported **6,172 cleaned synthetic lines**, **£329,945.00 synthetic net revenue**. These are not real-retailer metrics. The normal `compose up` binding to occupied 8501 was not represented as successful.

## Bugs reproduced and fixed

Each ETL correction below was first reproduced by a failing targeted test, then verified passing:

- Distinct source cancellation lines produced duplicate fact IDs after sign normalization: identity hashing now occurs before normalization, with JSON framing.
- Blank customer/country identifiers incorrectly became real segment values: blanks normalize to explicit unknown members.
- CSV type inference stripped leading zeros from identifiers: key columns load as text.
- Mixed text/numeric metadata in rejected Excel rows prevented quarantine Parquet serialization: rejected metadata now has an explicit nullable string schema. The first full-source run failed on this bug; the corrected full-source run completed.

UI acceptance covers seven pages, exact filtered KPIs, selected-scope RFM/cohorts, empty selections, missing/empty snapshots, unknown purchasers, unavailable forecasts, aggregate-export protection, cache invalidation and first-run offline sample generation. PostgreSQL tests cover repeated loads, tight revenue reconciliation, SQL execution, and rollback preserving the previous snapshot.

## Evidence and privacy boundaries

Raw downloads, processed line/customer records, local manifests, environments, database files, credentials and raw JUnit are gitignored. Only reviewed aggregates and source-labeled screenshots are published. Screenshots are real application captures, not HTML mockups. Power BI formulas are documented proposals requiring validation in Desktop. No paid services, deployment or commercial achievements are claimed.
