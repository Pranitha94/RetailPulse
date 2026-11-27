# RetailPulse

**Intelligent Retail Analytics and Sales Forecasting Platform**

A reproducible retail analytics project: Python cleans invoice lines, exports a PostgreSQL-compatible star schema, computes customer analytics, evaluates chronological revenue forecasts, and serves a seven-page Streamlit dashboard. Power BI consumes the same five star-schema CSVs; no prebuilt `.pbix` is claimed.

> **Two deliberately separate data modes.** The default is an offline, deterministic **SYNTHETIC SAMPLE**. `--mode uci` downloads the historical UCI Online Retail II workbook. Sample results are not evidence about the real retailer. See [data attribution](docs/DATA_SOURCE.md) and the run's `manifest.json` for provenance.

## What this demonstrates

- Explicit, reconciled handling of duplicates, invalid rows, missing customer IDs, returns, and cancellation signs.
- Stable fact/dimension keys, CSV interchange, and a transactional full-snapshot PostgreSQL loader.
- SQL revenue, order-value, growth, repeat-purchase, cohort, ranking, and RFM analysis.
- Positive-purchase RFM rules plus standardized log-RFM KMeans and agglomerative clustering comparison.
- A weekly seasonal-naive forecast versus additive damped Holt–Winters, selected on validation MAE rather than final-test error.
- Streamlit exploration and a documented Power BI build using consistent financial definitions.

**Audit:** [current audit and acceptance status](AUDIT_REPORT.md). Older CI/review records are historical evidence, not approval of later changes.

**Current verified delivery:** [104-test clean-clone results](reports/AUDIT_RESULTS.json) · [independent corrective review](reports/AUDIT_CODE_REVIEW.json) · [successful exact-revision GitHub CI](reports/AUDIT_CI_RESULT.json).

**Historical delivery:** [earlier completion report](COMPLETION_REPORT.md) · [earlier exact-revision CI](reports/CI_RESULT.json) · [earlier review](reports/CODE_REVIEW.json).

**Evidence, not badges:** [verification commands and results](reports/VERIFICATION.md) and [resume bullets](RESUME_BULLETS.md) are the places to check measured accomplishments. An included configuration is not proof that Docker, CI, Power BI, or a full-data run succeeded. Run-specific aggregates and model errors are written under `reports/<mode>/`; detailed data stays local.

## Actual historical-data dashboard

![RetailPulse executive overview — full UCI Online Retail II data](docs/screenshots/uci_overview.png)

Captured from the running application after the full source pipeline and PostgreSQL load. See the [full-data customer view](docs/screenshots/uci_customers.png), [full-data forecasting view](docs/screenshots/uci_forecast.png), and [measured business insights](reports/BUSINESS_INSIGHTS.md). Forecasting results include the baseline outperforming the validation-selected model on the final test; no improvement is claimed.

## Architecture

```mermaid
flowchart LR
    U[UCI archive / local CSV or Excel] --> E[Ingest all workbook sheets]
    S[Seeded synthetic sample] --> C[Clean and reconcile]
    E --> C
    C --> Q[Local quarantine + quality report]
    C --> T[Local cleaned Parquet]
    T --> A[RFM / clustering / cohorts]
    T --> F[Daily global forecast + held-out evaluation]
    T --> W[Five-table star schema]
    W --> P[(PostgreSQL retailpulse schema)]
    W --> B[Power BI CSV imports]
    T --> D[Streamlit app.py]
    A --> D
    F --> D
    C --> R[Metrics / provenance / business insights]
```

See [architecture and star ER diagram](docs/ARCHITECTURE.md) for grains, boundaries, and loader behavior.

## Quick start: no database required

Run commands from the repository root. The dashboard uses the current working directory as its project root, or the explicit `RETAILPULSE_PROJECT_ROOT` environment variable; it never derives writable data locations from `site-packages`. Only its designated default sample directory may be auto-generated; a missing external snapshot is an error, not permission to substitute synthetic data. Install Python **3.11 or newer** with venv/pip support. Use the same interpreter to install packages and run the project; do not mix bare `pip` with another Python installation. Internet access is needed for dependency installation, but sample generation itself is offline.

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
.\.venv\Scripts\python.exe -m retailpulse.cli run --mode sample --output data/processed/sample --reports reports/sample
.\.venv\Scripts\python.exe -m streamlit run app.py
```

If the Python launcher is unavailable, replace `py -3.11` with an explicit path to an installed Python 3.11+ executable. No shell activation or PowerShell execution-policy change is required.

### Linux / macOS / POSIX shell

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -r requirements-lock.txt
./.venv/bin/python -m pip install --no-deps -e .
./.venv/bin/python -m retailpulse.cli run --mode sample --output data/processed/sample --reports reports/sample
./.venv/bin/python -m streamlit run app.py
```

Open the localhost URL printed by Streamlit (normally port `8501`). The dashboard defaults to `data/processed/sample`. It reads generated local artifacts, not live database queries.

## Full historical source or your own file

Do not reuse the sample output folder for UCI data: the CLI's default output paths do **not** change automatically with `--mode`.

```powershell
# Windows: downloads/caches the archive, reads every workbook sheet.
.\.venv\Scripts\python.exe -m retailpulse.cli run --mode uci --output data/processed/uci --reports reports/uci
$env:RETAILPULSE_DATA_DIR = "data/processed/uci"
.\.venv\Scripts\python.exe -m streamlit run app.py

# A local workbook or CSV must have the documented source column names.
.\.venv\Scripts\python.exe -m retailpulse.cli run --mode file --input "path/to/transactions.xlsx" --output data/processed/custom --reports reports/custom
```

```bash
# POSIX equivalents
./.venv/bin/python -m retailpulse.cli run --mode uci --output data/processed/uci --reports reports/uci
RETAILPULSE_DATA_DIR=data/processed/uci ./.venv/bin/python -m streamlit run app.py
./.venv/bin/python -m retailpulse.cli run --mode file --input path/to/transactions.csv --output data/processed/custom --reports reports/custom
```

Use dedicated, non-overlapping output/report directories. Runs stage results privately, refuse unrelated files, and publish after successful stages; an existing writer lease prevents overlapping writers. A lease left by a forced termination must only be removed after confirming its recorded process is inactive. Version-2 manifests bind dashboard data/forecast bytes to hashes. This is not a distributed transaction with PostgreSQL or a power-loss recovery journal.

The downloaded archive's SHA-256 and size are measured into `provenance.json`; no fixed checksum is asserted here. The download is streamed, but Excel ingestion and analytics are in-memory. Use a machine with enough memory for the complete workbook. A future forecast starts after the dataset's last historical date, **not after today's date**.

## Optional PostgreSQL warehouse

Use a **dedicated disposable database**. `--postgres` replaces the five existing tables' contents inside the `retailpulse` schema; it is not an append/upsert loader. Back up anything valuable in that schema first. No database is required for the dashboard.

```powershell
Copy-Item .env.example .env
# Edit .env: set RETAILPULSE_DATABASE_URL to your dedicated database URL.
# With Docker installed and its engine running:
docker compose up -d db
.\.venv\Scripts\python.exe -m retailpulse.cli run --mode sample --output data/processed/sample --reports reports/sample --postgres
```

```bash
cp .env.example .env
# Edit .env for your dedicated database, then:
docker compose up -d db
./.venv/bin/python -m retailpulse.cli run --mode sample --output data/processed/sample --reports reports/sample --postgres
```

Compose's database binds to loopback port `${RETAILPULSE_DB_PORT:-55440}` on the host; inside Compose, the hostname is `db` and port is `5432`. Match the URL password to `RETAILPULSE_DB_PASSWORD`; URL-encode reserved password characters. The default development password is not suitable for deployment. The CLI loads `.env`; for the dashboard, set/export `RETAILPULSE_DATA_DIR` explicitly when selecting a non-default dataset. Never commit `.env`.

For the containerized sample demo:

```bash
docker compose up --build -d
# Inspect readiness/logs; do not assume a successful build proves app health.
docker compose ps
docker compose logs --tail 100 app
# Stop services without deleting persistent volumes:
docker compose down
```

If another application already owns port `8501`, leave it alone and start this demo on a free loopback port instead (this alternative was exercised on `8505`):

```bash
docker compose up -d db
docker compose run -d --no-deps -p 127.0.0.1:8505:8501 --name retailpulse-demo app
# Stop this one-off demo when finished:
docker stop retailpulse-demo
```

Check [verification](reports/VERIFICATION.md) for the precise build, runtime, database, and port checks performed in the delivery environment.

## Financial definitions

| Metric | Implemented meaning |
|---|---|
| Net revenue | Sum of signed cleaned `quantity × price`, rounded per line to four decimals. |
| Positive-line gross | Sum of positive revenue lines; not an accounting gross-sales certification. |
| Returns value | Positive magnitude of negative revenue lines. `net = gross − returns`. |
| Cancellation | Invoice starts with `C`, case-insensitive; quantity becomes `−abs(quantity)` exactly once. |
| Positive-order AOV | Positive-line gross divided by distinct invoices containing positive revenue. |
| Net per document | Net revenue divided by all distinct invoices, including cancellation documents. |
| Repeat purchase rate | Known positive purchasers with more than one distinct positive invoice / all known positive purchasers in the scope. |

Unknown customers retain their revenue but do not enter RFM, cohorts, or repeat-customer denominators. Costs, profit, stock levels, causal campaign uplift, and customer lifetime value are not available. See [dictionary](docs/DATA_DICTIONARY.md) and [limitations](docs/LIMITATIONS.md).

## Explore and reproduce

Dashboard navigation: **Executive overview**, **Sales**, **Customers**, **Products**, **Geography**, **Forecast**, and **Data quality**. Customer RFM/cohorts recompute within the selected date/country scope, so acquisition is first observed purchase in that selection; global cluster diagnostics remain explicitly unfiltered. Forecast artifacts are global, and the pipeline quality reconciliation is global with a separate selected-scope profile. Date/country slicing must not be presented as a retrained scoped forecast. Actual **SYNTHETIC SAMPLE** screenshots are included for the [executive overview](docs/screenshots/overview.png), [customers and cohorts](docs/screenshots/customers.png), and [forecasting](docs/screenshots/forecast.png). These are captures of the running application, not real-retailer performance claims.

```powershell
# Unit/UI checks; PostgreSQL tests skip unless a database URL is provided.
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check src tests app.py
```

```bash
./.venv/bin/python -m pytest -q
./.venv/bin/python -m ruff check src tests app.py
```

The PostgreSQL integration test loads a synthetic snapshot twice and executes the SQL files. Do not point it at a UCI warehouse you want to preserve: it replaces that snapshot. See [SQL guide](docs/SQL_GUIDE.md) for queries and checks. `requirements-lock.txt` is the exact dependency snapshot captured from the project's Python 3.11 environment, including test tools; the quick start installs it before the package. Python 3.11 is the reference native environment. Package/platform availability can differ on other interpreters. For a deliberately refreshed environment, `python -m pip install -e ".[dev]"` resolves the broader `pyproject.toml` ranges instead, but that is not the same pinned environment or a verified cross-platform build.

### Generated artifacts

| Location | Contents |
|---|---|
| `data/processed/<mode>/transactions.parquet` | Cleaned line-level local data. |
| `data/processed/<mode>/quarantine.parquet` | Invalid rows and generic rejection reason. |
| `data/processed/<mode>/customers.parquet` | Known positive-purchase RFM, rules, and cluster labels. |
| `data/processed/<mode>/cohorts.csv` | Observed-window monthly purchase retention. |
| `data/processed/<mode>/daily.csv`, `backtest.csv`, `future.csv` | Calendar-day actuals, final-test predictions, and separate forward forecast, when sufficient history exists. |
| `data/processed/<mode>/powerbi/` | `fact_sales` and four dimension CSVs. |
| `data/processed/<mode>/manifest.json` | Source label, report location, and run metrics. |
| `reports/<mode>/` | `metrics.json`, `provenance.json`, and generated `BUSINESS_INSIGHTS.md`. |

Raw/downloaded data, detailed processed data, and run folders are gitignored. Share reviewed aggregate evidence rather than customer-level records.

### Spreadsheet-download safety

Dashboard CSV downloads quote every cell and prefix formula-like **text** with an apostrophe, including ASCII/full-width formula prefixes after whitespace/control characters. Numeric negative values remain numeric; the source DataFrame and warehouse business identifiers are not rewritten. This protects the initial spreadsheet import, **not every save/reopen workflow**—spreadsheet applications may strip escapes when rewriting CSV. Power BI star exports retain literal source identifiers and should be imported directly with explicit Text key types, not opened/resaved through Excel. See the [OWASP CSV Injection guidance](https://owasp.org/www-community/attacks/CSV_Injection).

## Documentation

- [Architecture and ER diagram](docs/ARCHITECTURE.md)
- [Source attribution and provenance](docs/DATA_SOURCE.md)
- [Data dictionary and cleaning policy](docs/DATA_DICTIONARY.md)
- [SQL guide](docs/SQL_GUIDE.md)
- [Power BI import, calendar, DAX, and manual dashboard build](docs/POWER_BI.md)
- [Interview preparation: 36 questions with answers](docs/INTERVIEW_PREPARATION.md)
- [Two-minute demonstration script](docs/DEMO_SCRIPT.md)
- [Beginner-friendly component guide](docs/BEGINNER_GUIDE.md)
- [Current comprehensive audit](AUDIT_REPORT.md) and [verified features](reports/VERIFIED_FEATURES.md)
- [Limitations and production next steps](docs/LIMITATIONS.md)
- [Verification evidence](reports/VERIFICATION.md) · [Resume bullets](RESUME_BULLETS.md)

Code is [MIT licensed](LICENSE), copyright RetailPulse contributors. The source dataset has a separate license and attribution documented in [DATA_SOURCE.md](docs/DATA_SOURCE.md).
