# Architecture

## System boundary

RetailPulse is a local batch analytics application, not a live transactional service. `app.py` launches Streamlit; `retailpulse.cli` orchestrates ETL, analytics, forecasting, exports, and the optional warehouse load. The dashboard consumes files from `RETAILPULSE_DATA_DIR` (default `data/processed/sample`), not PostgreSQL. Power BI is a separately constructed consumer of exported CSVs.

```mermaid
flowchart TB
    subgraph Inputs
        U[UCI ZIP: cached archive + measured SHA-256]
        I[Local CSV / all sheets of Excel]
        S[Seeded offline synthetic generator]
    end
    U --> I
    I --> C[etl.clean: deterministic policy + reconciliation]
    S --> C
    C --> Q[quarantine.parquet: rejected local lines]
    C --> T[transactions.parquet: accepted local lines]
    T --> A[analytics: KPIs, RFM, clusters, cohorts]
    T --> F[forecast: calendar-day net revenue]
    T --> W[warehouse.star_schema]
    W --> X[Five CSV exports]
    W --> P[(PostgreSQL retailpulse schema)]
    A --> M[metrics / provenance / manifest / insights]
    F --> M
    C --> M
    A --> V[Streamlit: seven pages]
    F --> V
    T --> V
    M --> V
    X --> B[Manual Power BI model]
    P --> SQL[Reusable PostgreSQL SQL analysis]
```

## Modules and contracts

| Module | Responsibilities |
|---|---|
| `etl.py` | Source download/extraction, workbook/CSV read, synthetic generation, cleaning, JSON writing. |
| `analytics.py` | Financial KPIs, known-customer positive-purchase RFM/rules, KMeans/agglomerative comparison, cohort grid. |
| `forecast.py` | Daily net series, chronological validation/test split, weekly baseline and damped additive Holt–Winters, metrics, future forecast. |
| `warehouse.py` | Stable keys, fact/dimension dataframes, CSV export, schema DDL and transactional PostgreSQL replacement. |
| `cli.py` | End-to-end run, source label, output folders, optional load, generated evidence. |
| `dashboard.py` / `app.py` | Local file consumption, navigation, filtering, charts, and exports. |
| `sql/analytics/` | Read-only analytical queries against the warehouse snapshot. |

## Star schema and grain

One fact row is one retained cleaned business line, not one order and not one customer. An invoice may have multiple products/lines. Exact source duplicates are removed before validation. `invoice` remains a degenerate document identifier on the fact; no order-header table is invented.

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_SALES : date_key
    DIM_CUSTOMER ||--o{ FACT_SALES : customer_key
    DIM_PRODUCT ||--o{ FACT_SALES : product_key
    DIM_COUNTRY ||--o{ FACT_SALES : country_key
    DIM_DATE {
        integer date_key PK
        date date UK
        integer year
        integer month
        integer day_of_week
    }
    DIM_CUSTOMER {
        bigint customer_key PK
        text customer_id UK
    }
    DIM_PRODUCT {
        bigint product_key PK
        text product_id UK
        text description
    }
    DIM_COUNTRY {
        bigint country_key PK
        text country UK
    }
    FACT_SALES {
        text line_id PK
        text invoice
        integer date_key FK
        bigint customer_key FK
        bigint product_key FK
        bigint country_key FK
        timestamp invoice_date
        numeric quantity
        numeric price
        numeric revenue
        boolean is_cancellation
        boolean is_return
        text source_sheet
        bigint source_row
    }
```

- Customer/product/country keys use the first 15 hexadecimal digits of SHA-256 of the business identifier. Dimension construction checks uniqueness of those surrogate keys. They are stable identifiers, **not encryption or anonymization**.
- `line_id` is a SHA-256 digest of a JSON array of typed representations of the eight retained **source business fields**, in a fixed order, before type/sign/key normalization. JSON framing avoids ambiguous delimiter concatenation; source sheet/row coordinates are excluded. Changes to source values or parsing representations can change the key, even if normalized analytical values are equivalent.
- Product descriptions are selected deterministically by sorted product ID/description; this is a single representative description, not a slowly changing dimension or verified historical label.
- `dim_date` contains only dates observed among accepted lines. It is **not** a gap-free calendar. Forecasting separately fills missing calendar days with zero; Power BI needs calendar completion before classic time intelligence.
- Customer identity and country are independent fact relationships. The customer dimension does not assert that a customer has one unchanging country.

## Financial and quality boundaries

Cleaning keeps unknown-customer revenue, drops the first-stage exact duplicate copies, quarantines invalid business keys/timestamps/prices/quantities, then normalizes cancellation quantity to `-abs(quantity)`. All negative quantities are returns; a return need not be a cancellation. Net revenue is signed, not gross with returns silently discarded. The [dictionary](DATA_DICTIONARY.md) defines all denominators.

The quality invariant is `raw_rows = duplicate_rows + quarantined_rows + clean_rows`. The monetary invariant is `net_revenue = gross_revenue - returns_value`, subject to floating-point summation tolerance. These are not a reconciliation to an external accounting ledger.

## Warehouse replacement and failure behavior

`load_postgres` obtains a transaction-level advisory lock, creates the five tables/indexes if absent, deletes facts then dimension contents in foreign-key-safe order, and copies dimensions before facts. PostgreSQL constraints enforce primary/foreign keys and positive prices/nonzero quantities. Operations are scoped to the `retailpulse` schema. This is a serialized **full snapshot replacement**, not CDC, merge, or incremental history. A failing database transaction rolls back its changes.

Ordered `DELETE` preserves old tuples for established repeatable-read snapshots. FK lookup indexes bound refresh lookup costs; dead tuples require PostgreSQL vacuum. Separate READ COMMITTED statements are not guaranteed one shared snapshot. Pre-existing incompatible schemas are not migrated automatically. Use a dedicated database and back up valuable data.

Local output files are written before database loading and are not committed as one atomic bundle. A failed run can therefore leave partial/new files beside old artifacts. Do not treat file existence as a successful run: inspect `manifest.json`, `metrics.json`, logs, and verification evidence. Download writes use a temporary `.part` archive before rename, but the remaining pipeline is not an atomic publication system.

## Evaluation and disclosure

RFM rules are descriptive; clustering fits log-transformed standardized RFM with deterministic KMeans seed. Both algorithms fit all eligible customers; silhouette evaluation samples at most 2,000 customers. This does not establish intervention efficacy.

Forecasting uses train → validation → untouched final test in chronological order. Selection uses validation MAE. Both candidates are evaluated after refitting on train+validation; only the selected model is refit on all history for a separate forward forecast. The model is global across countries. There are no prediction intervals, annual seasonality, exogenous regressors, or production retraining service.

## Operational boundary

Detailed data and local configuration stay gitignored. The code license and source-data license are separate. Docker/CI configuration and automated tests support reproducibility; actual executed checks belong in [verification](../reports/VERIFICATION.md), not inferred from this diagram. See [limitations](LIMITATIONS.md) for production gaps.
