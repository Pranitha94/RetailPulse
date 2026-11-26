# Data dictionary and metric contracts

Implementation references: `src/retailpulse/etl.py`, `analytics.py`, `forecast.py`, and `warehouse.py`. Raw source definitions and attribution are in [DATA_SOURCE.md](DATA_SOURCE.md). All money is interpreted as GBP; there is no currency conversion, tax adjustment, inflation adjustment, or cost model.

## Input contract

CSV and Excel inputs must contain these exact source column names. The loader concatenates **all** Excel sheets and adds `source_sheet`. It does not automatically map alternative names such as `InvoiceNo`, `UnitPrice`, or `CustomerID`.

| Source column | Clean name | Meaning and policy |
|---|---|---|
| `Invoice` | `invoice` | Document identifier, converted to stripped text; missing/empty values quarantined. Leading `C`/`c` means cancellation. |
| `StockCode` | `product_id` | Product/business code as stripped text; missing/empty values quarantined. Non-merchandise codes are not automatically excluded. |
| `Description` | `description` | Product description; null becomes `Unknown description`. |
| `Quantity` | `quantity` | Numeric, finite, nonzero. Negative values retained; cancellation rows become `-abs(quantity)`. Fractional quantities are not rejected. |
| `InvoiceDate` | `invoice_date` | Parsed timezone-naive timestamp, allowing mixed valid date/date-time formats element by element; unparseable values quarantined. No timezone conversion is applied. |
| `Price` | `price` | Numeric, finite, strictly positive unit price. Zero/negative prices quarantined. |
| `Customer ID` | `customer_id` | Stripped text; trailing `.0` removed; null and blank values become `UNKNOWN`. |
| `Country` | `country` | Stripped text; null and blank values become `Unknown`. Country-name aliases are not fully standardized. |

CSV ingestion explicitly reads `Invoice`, `StockCode`, and `Customer ID` as strings to preserve leading zeros. Excel identifier cells should also be supplied as text: numeric cells with a display-only leading-zero format do not carry that identifier text through ordinary value inference. Missing **columns** cause a `ValueError`, not row quarantine. A supplied `source_sheet` column is retained; otherwise the label is `input`.

## Cleaning sequence and traceability

1. Rename the eight required fields; assign sheet-local `source_row` starting at 2, representing the assumed one-row header layout.
2. Remove exact duplicates across the eight business fields, **before** type conversion and sign normalization. Keep the first occurrence, including when duplicated across sheets. This may remove genuine identical repeated scans. Create `line_id` from these retained pre-normalization source fields using JSON framing and SHA-256.
3. Coerce quantity/price/timestamps and strip invoice/product/country fields. Convert description, customer ID, and sheet metadata to nullable strings so mixed-type rejected rows remain serializable. Quarantine invalid keys, timestamps, zero/non-finite quantities, nonpositive/non-finite prices, and nonfinite revenue caused by multiplication or four-decimal rounding overflow.
4. Strip/fill customer identity and fill missing description/country values; derive cancellation/return flags, signed revenue, and `date_key`.

Deduplication is not a fuzzy match, and is not repeated after normalization. Distinct retained source lines remain distinct even when their cleaned values converge; the pre-normalization line key prevents sign normalization from collapsing them. The hash represents parsed field string values, not original file bytes or a guaranteed cross-format identity. Most invalid rows use a generic reason; computed-revenue overflow has the distinct reason `nonfinite computed revenue`. Net/gross/returns totals must also be finite; unrepresentable aggregate totals raise before processed files or reports are published.

## Cleaned line fields

| Field | Type / derivation |
|---|---|
| `is_cancellation` | Boolean: invoice starts with `C`, case-insensitive. |
| `is_return` | Boolean: normalized quantity is negative. All cancellation lines are therefore returns under this policy, but other negative-quantity lines also qualify. |
| `revenue` | Signed `quantity * price`, rounded to four decimals per line; stored/calculated in Python using floating point. |
| `date_key` | Integer `YYYYMMDD` derived from invoice timestamp. |
| `line_id` | SHA-256 hexadecimal string over a JSON array of the string representations of the eight retained source business fields, before normalization; not a source-issued line identifier. |
| `source_sheet` | Original sheet label, or `input`. |
| `source_row` | First retained source occurrence's assumed worksheet/CSV row coordinate. |

`quarantine.parquet` contains rejected rows and a generic invalid-field reason or `nonfinite computed revenue`; it is not a public example dataset.

## Star-schema CSV and PostgreSQL types

Exports live in `data/processed/<mode>/powerbi/`. See the [ER diagram](ARCHITECTURE.md).

| Table | Columns |
|---|---|
| `dim_customer` | `customer_key` bigint PK; `customer_id` unique text, including `UNKNOWN` when present. |
| `dim_product` | `product_key` bigint PK; `product_id` unique text; representative `description` text. |
| `dim_country` | `country_key` bigint PK; `country` unique text. |
| `dim_date` | `date_key` integer PK; `date` unique date; `year`, `month`, `day_of_week` integers. Monday is 0; Sunday is 6. **Observed dates only.** |
| `fact_sales` | `line_id` text PK; `invoice` text; the four dimension FKs; `invoice_date` timestamp; `quantity`, `price`, `revenue` numeric; `is_cancellation`, `is_return` booleans; `source_sheet` text; `source_row` bigint. |

Surrogate customer/product/country keys are SHA-256-derived integers. Preserve them as **Text on CSV import into Power BI**, on both sides of each relationship. Do not open/save the CSV through a spreadsheet first. Detailed import and calendar instructions are in [POWER_BI.md](POWER_BI.md).

## Financial and customer metrics

| Output | Contract |
|---|---|
| `net_revenue` | Sum of all accepted signed revenue. |
| `gross_revenue` | Sum of revenue > 0: positive-line gross, not gross profit. |
| `returns_value` | Negative of the sum of revenue < 0, reported as a positive magnitude. |
| `orders` | Distinct invoice documents across all accepted lines, including cancellation documents. |
| `positive_orders` | Distinct invoices represented by at least one positive revenue line. |
| `positive_order_aov` | `gross_revenue / positive_orders`; zero if the denominator is empty in Python. |
| `net_per_document` | `net_revenue / orders`; zero if the denominator is empty in Python. |
| `customers` | Known customer IDs appearing on any accepted line, including return-only customers. |
| `purchasing_customers` | Known customer IDs on positive revenue lines. |
| `repeat_purchase_rate` | Fraction of known purchasers with >1 distinct positive invoice in the supplied scope; zero when no purchasers exist. |

Count distinct invoices, not lines, for order metrics. These order denominators are not additive across product/country slices. A cancellation is not added again as a separate deduction: signed revenue already includes it. There is no source link pairing a return to its original purchase.

## Customer and forecasting artifacts

`customers.parquet` includes `customer_id`, `recency` (days since last positive purchase, minimum 1), `frequency` (distinct positive invoices), `monetary` (positive-purchase spend), `segment`, `kmeans`, and `agglomerative`.

The default RFM reference is midnight after the maximum accepted invoice date. Segment rules are ordered: **Champions** if recency ≤30 and frequency ≥5; otherwise **At risk** if recency >90; otherwise **New / one-time** if frequency =1; otherwise **Active**. Rule labels are heuristics, not observed churn outcomes. SQL recency uses calendar-date subtraction; Python uses elapsed timedeltas, which can differ by a day for intraday purchases. Cluster `-1` means clustering unavailable for a small/degenerate input, not a learned outlier.

`cohorts.csv` contains `cohort` (`YYYY-MM` first observed positive-purchase month), zero-based month `period`, `active_customers`, fixed `cohort_size`, and `retention`. Known positive purchasers only. Zero activity is filled through the final accepted transaction month, including late returns or unknown-customer activity; future unobserved periods are omitted.

`daily.csv` has `date`, `net_revenue`, including zero-filled absent calendar days. `backtest.csv` contains final-test `date`, `actual`, `seasonal_naive`, and `holt_winters`. `future.csv` has `date`, `forecast` for the selected model, with no actual values or prediction interval. Forecast outputs are unavailable when history is insufficient.

## Quality and provenance fields

`quality` in `metrics.json` includes `raw_rows`, `duplicate_rows`, `quarantined_rows`, `clean_rows`, `unknown_customer_rows`, `cancellation_positive_quantity`, and net/gross/returns totals. Unknown-customer and cancellation-anomaly counts describe **accepted** rows. Row counts reconcile before any analytical exclusions; `raw_rows = duplicate_rows + quarantined_rows + clean_rows`.

`provenance.json` identifies sample/UCI/custom mode. UCI adds source URL, DOI, license, measured archive `sha256`, and `archive_bytes`; sample adds its random seed. `manifest.json` associates the processed folder with its reports and metrics. Custom-file mode does not currently record a content hash. Do not interpret elapsed runtime from one run as a benchmark.
