# SQL guide

All files under `sql/analytics/` are PostgreSQL queries against the five-table `retailpulse` schema. They are read-only; the **loader and integration tests are not**. Load an isolated snapshot first using the [README](../README.md). The warehouse is optional for Streamlit and Power BI CSV exports.

## Run queries

The CLI reads `RETAILPULSE_DATABASE_URL` from `.env`, but `psql` does not automatically read that file. Set/export the URL in the shell separately. Use your own dedicated local-development database credentials; do not paste credentials into shared logs or commit them.

```powershell
# Windows PowerShell: replace the placeholder, or use your existing shell variable.
$env:RETAILPULSE_DATABASE_URL = "postgresql://USER:PASSWORD@127.0.0.1:55440/retailpulse"
psql "$env:RETAILPULSE_DATABASE_URL" -v ON_ERROR_STOP=1 -f sql/analytics/monthly_revenue.sql
```

```bash
# POSIX: replace the placeholder with your dedicated database URL.
export RETAILPULSE_DATABASE_URL='postgresql://USER:PASSWORD@127.0.0.1:55440/retailpulse'
psql "$RETAILPULSE_DATABASE_URL" -v ON_ERROR_STOP=1 -f sql/analytics/monthly_revenue.sql
```

If PostgreSQL tools are not on PATH, invoke `psql` by its installation path. With a running Compose database, no host `psql` installation is needed:

```bash
docker compose exec -T db psql -U retailpulse -d retailpulse -v ON_ERROR_STOP=1 < sql/analytics/monthly_revenue.sql
```

The input-redirection example is for a POSIX shell. In PowerShell, pipe `Get-Content sql/analytics/monthly_revenue.sql` into the same `docker compose exec -T db psql ...` command.

## Query catalog and denominators

| File | Output and interpretation |
|---|---|
| `monthly_revenue.sql` | Calendar year/month net revenue and positive-line gross for observed transaction months. Returns are retained in net. No gap filling in this query. |
| `yearly_revenue.sql` | Net revenue by calendar year. Boundary years may be incomplete. |
| `order_value.sql` | Signed net / all distinct documents, separately from positive-line gross / positive-invoice count. Empty denominator returns SQL NULL. |
| `repeat_purchases.sql` | Known customers with positive revenue; repeat means >1 distinct positive invoice in the whole loaded snapshot. Returns-only customers and `UNKNOWN` excluded. |
| `growth.sql` | Monthly signed net, complete month series between observed bounds, zero fill, `LAG`, and `(current − prior) / abs(prior)`. Prior zero or first month gives NULL. |
| `product_ranking.sql` | Top 25 output rows by descending net-revenue dense rank, with product code and representative description. Ties share rank, but `LIMIT 25` may cut a tie group. No deterministic secondary order is promised within ties. |
| `country_ranking.sql` | Country net-revenue ranking and distinct invoice documents. Distinct document counts across countries are not additive. |
| `returns_cancellations.sql` | Lines/documents/signed revenue grouped by both booleans. Cancellations and returns are related, not interchangeable, concepts. |
| `rfm.sql` | Known positive-purchase customer calendar-day recency, positive distinct-invoice frequency, positive spend. Does not output Python rule segments or cluster labels. |
| `cohort_retention.sql` | Acquisition month from first observed positive purchase; cohort size, zero-based period, active known positive purchasers, retention. Fills zero activity through the final accepted transaction month, including late returns and unknown-customer activity. |

RFM SQL recency uses date subtraction. Python uses elapsed days between timestamps and a midnight reference; intraday timestamps can make Python recency one day lower. Other contract differences are explicit: SQL division on an empty denominator is NULL while Python KPIs commonly use zero. Compare like definitions rather than demanding byte-identical outputs.

## Scope a query consciously

The supplied files analyze the entire loaded snapshot. Add predicates in an adapted query or a CTE rather than assuming dashboard filters affect SQL:

```sql
SELECT d.year, d.month, SUM(f.revenue) AS net_revenue
FROM retailpulse.fact_sales AS f
JOIN retailpulse.dim_date AS d USING (date_key)
JOIN retailpulse.dim_country AS c USING (country_key)
WHERE c.country = 'United Kingdom'
  AND d.date >= DATE '2010-01-01'
  AND d.date < DATE '2011-01-01'
GROUP BY d.year, d.month
ORDER BY d.year, d.month;
```

A cohort's “first purchase” means first observed purchase in the data supplied to acquisition logic. If you filter before acquisition, you change that definition. For comparable retention, compute acquisition on the intended full history, then restrict reporting periods. A newly acquired customer is not proven new to the retailer before the observation window.

## Reconciliation checks

```sql
-- Compare to the same snapshot's metrics.json, using a numeric tolerance.
SELECT COUNT(*) AS fact_rows,
       SUM(revenue) AS net_revenue,
       SUM(CASE WHEN revenue > 0 THEN revenue ELSE 0 END) AS gross_revenue,
       -SUM(CASE WHEN revenue < 0 THEN revenue ELSE 0 END) AS returns_value
FROM retailpulse.fact_sales;

-- An enforced FK should make this zero; useful for external CSV models too.
SELECT COUNT(*) AS unmatched_customer_keys
FROM retailpulse.fact_sales AS f
LEFT JOIN retailpulse.dim_customer AS c USING (customer_key)
WHERE c.customer_key IS NULL;

-- Under the current sign policy this should be zero.
SELECT COUNT(*) AS invalid_cancellation_signs
FROM retailpulse.fact_sales
WHERE is_cancellation AND quantity >= 0;
```

Repeat unmatched-key checks for country/product/date. Confirm `line_id` uniqueness and no double-negative cancellations. Database constraints provide structural checks, not a financial-ledger reconciliation or a proof of source completeness.

## Integration-test safety and evidence

```powershell
# Reads RETAILPULSE_DATABASE_URL from the shell, not automatically from .env.
.\.venv\Scripts\python.exe -m pytest tests/test_warehouse.py -m postgres -q
```

```bash
./.venv/bin/python -m pytest tests/test_warehouse.py -m postgres -q
```

The integration test skips without a URL. When enabled it loads a **synthetic snapshot twice**, checks row count/revenue consistency, and executes the SQL catalog. It replaces the existing `retailpulse` snapshot, so do not run it against a preserved UCI load or any shared production database. Reload UCI afterwards if needed. The test's query-execution assertions are smoke checks, not exhaustive business-answer oracle tests for every SQL file. Actual run status and counts belong in [VERIFICATION.md](../reports/VERIFICATION.md).
