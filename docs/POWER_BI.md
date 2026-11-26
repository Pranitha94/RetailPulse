# Power BI: five CSVs to a manual report

## Delivery boundary

RetailPulse generates CSVs and this build guide. **Power BI Desktop was not installed in the delivery environment**, so report construction is manual on a machine with Desktop. The project does **not** generate or claim to have tested a `.pbix`, a published Power BI service report, a refresh gateway, or an RLS model. DAX below is a proposed semantic layer to validate in Power BI Desktop, not recorded Power BI execution evidence. Use [verification](../reports/VERIFICATION.md) for actual checks performed.

First run the pipeline from the [README](../README.md), choosing one mode. Use **only one run folder** for the model; never combine sample dimensions with a UCI fact table.

## 1. Import exactly five star-schema CSVs

In Power BI Desktop, use **Get data → Text/CSV → Transform Data**, once per file under `data/processed/<mode>/powerbi/`:

1. `fact_sales.csv`
2. `dim_customer.csv`
3. `dim_product.csv`
4. `dim_country.csv`
5. `dim_date.csv`

Rename queries to those exact table names so the formulas below match. Prefer a Power Query text parameter for the run-folder root rather than five unrelated hardcoded paths. Record the run's source mode/date window in a report subtitle; a sample report must say **SYNTHETIC SAMPLE**.

### Preserve keys before automatic conversion

Microsoft documents a 15-digit precision limit for Decimal number, while Whole number supports 64-bit integers; some visuals have a lower safe integer limit. RetailPulse's surrogate identifiers are not quantities: this guide deliberately imports them as **Text** throughout to avoid an intermediate floating-point conversion or unsafe visual formatting.[2]

In Power Query, remove the automatically created **Changed Type** step **before** setting explicit types. Converting an already-rounded number to text cannot recover the original key: restart from the CSV if that happened. Do not roundtrip these exports through Excel.

| Columns | Required import type |
|---|---|
| `customer_key`, `product_key`, `country_key` in facts **and** dimensions | Text; exact digit strings on both sides. |
| `line_id`, `invoice`, `customer_id`, `product_id`, `country`, `description`, `source_sheet` | Text, preserving leading zeros. |
| `date_key` in facts and date dimension | Whole number; same type on both sides. |
| `date` | Date. |
| `invoice_date` | Date/Time; source has no timezone. |
| `quantity` | Decimal number; source validation does not guarantee integer quantities. |
| `price`, `revenue` | Fixed decimal number for the four-decimal reporting contract; reconcile totals after import. |
| `is_cancellation`, `is_return` | True/False. |
| `year`, `month`, `day_of_week`, `source_row` | Whole number. |

For example, apply a type step to a fresh fact CSV with **no earlier numeric coercion**:

```powerquery
Table.TransformColumnTypes(
    #"Promoted Headers",
    {{"customer_key", type text}, {"product_key", type text},
     {"country_key", type text}, {"line_id", type text},
     {"invoice", type text}, {"date_key", Int64.Type},
     {"invoice_date", type datetime}, {"quantity", type number},
     {"price", Currency.Type}, {"revenue", Currency.Type},
     {"is_cancellation", type logical}, {"is_return", type logical},
     {"source_sheet", type text}, {"source_row", Int64.Type}}
)
```

This is a fragment to place after that query's promoted-header step, not a standalone query.

## 2. Complete the calendar, then mark the date table

**Important:** exported `dim_date.csv` contains only dates observed in accepted transactions. Real data may have gaps. Microsoft requires unique, non-null, contiguous dates for the marked date column used by classic time intelligence.[3] Do not simply click “Mark as date table” and assume an observed-only dimension is valid.

In the imported `dim_date` query, keep the initial CSV/header step and replace the remaining transformation with a complete calendar. The following M expression assumes `#"Promoted Headers"` is that existing step:

```powerquery
let
    Observed = Table.TransformColumnTypes(#"Promoted Headers", {{"date", type date}}),
    FirstDate = Date.StartOfYear(List.Min(Observed[date])),
    LastDate = Date.EndOfYear(List.Max(Observed[date])),
    Days = List.Dates(FirstDate, Duration.Days(LastDate - FirstDate) + 1, #duration(1,0,0,0)),
    Calendar = Table.FromList(Days, Splitter.SplitByNothing(), {"date"}),
    Typed = Table.TransformColumnTypes(Calendar, {{"date", type date}}),
    Keys = Table.AddColumn(Typed, "date_key", each Date.Year([date])*10000 + Date.Month([date])*100 + Date.Day([date]), Int64.Type),
    Years = Table.AddColumn(Keys, "year", each Date.Year([date]), Int64.Type),
    Months = Table.AddColumn(Years, "month", each Date.Month([date]), Int64.Type),
    Weekdays = Table.AddColumn(Months, "day_of_week", each Date.DayOfWeek([date], Day.Monday), Int64.Type),
    YearMonths = Table.AddColumn(Weekdays, "YearMonth", each Date.ToText([date], "yyyy-MM"), type text)
in
    YearMonths
```

If editing the entire query in Advanced Editor, retain/define the original CSV `Source` and promoted-header steps above this expression, or use a separate staging query and reference it instead. There is no sixth CSV import: this expands the imported date query. Empty source exports must be resolved before building this calendar.

After **Close & Apply**, select `dim_date` → **Table tools → Mark as date table**, and select `date`. Use this explicit date table for slicers/axes, not an automatically generated invoice timestamp hierarchy.[3] Added calendar dates represent possible reporting dates, **not proof of zero trading or complete collection**. First and last source months/years can be partial even though the calendar covers complete years.

## 3. Establish relationships

In Model view create four active **one-to-many**, **single direction** relationships, filtering from dimension to fact:

| One side | Many side |
|---|---|
| `dim_date[date_key]` | `fact_sales[date_key]` |
| `dim_customer[customer_key]` | `fact_sales[customer_key]` |
| `dim_product[product_key]` | `fact_sales[product_key]` |
| `dim_country[country_key]` | `fact_sales[country_key]` |

Use the [ER diagram](ARCHITECTURE.md) as the target. Do not relate dimensions to each other, create many-to-many joins, or enable bidirectional filtering to hide a key mismatch. Confirm unique dimension keys and no unmatched fact keys. Hide technical keys, line hashes, and source coordinates from report consumers. Do not summarize identifier columns.

## 4. Create base measures

Create each expression below as its own measure. Format money as GBP with two display decimals while retaining underlying four-decimal line amounts; percentages as percentages. A blank `DIVIDE` result deliberately means no valid denominator, whereas the Python KPI helper uses zero for empty scopes. Never call net-per-document “purchase AOV.”

```dax
Net Revenue = SUM(fact_sales[revenue])

Positive-line Gross =
CALCULATE(SUM(fact_sales[revenue]), fact_sales[revenue] > 0)

Returns Value =
-CALCULATE(SUM(fact_sales[revenue]), fact_sales[revenue] < 0)

Documents = DISTINCTCOUNT(fact_sales[invoice])

Positive Orders =
CALCULATE(DISTINCTCOUNT(fact_sales[invoice]), fact_sales[revenue] > 0)

Positive-order AOV = DIVIDE([Positive-line Gross], [Positive Orders])

Net per Document = DIVIDE([Net Revenue], [Documents])

Returns to Gross = DIVIDE([Returns Value], [Positive-line Gross])

Cancellation Documents =
CALCULATE(DISTINCTCOUNT(fact_sales[invoice]), fact_sales[is_cancellation] = TRUE())

Known Purchasing Customers =
CALCULATE(
    DISTINCTCOUNT(fact_sales[customer_key]),
    fact_sales[revenue] > 0,
    dim_customer[customer_id] <> "UNKNOWN"
)

Known Repeat Purchasers =
SUMX(
    FILTER(VALUES(dim_customer[customer_key]),
        CALCULATE(SELECTEDVALUE(dim_customer[customer_id])) <> "UNKNOWN"),
    IF(CALCULATE([Positive Orders]) > 1, 1, 0)
)

Repeat Purchase Rate =
DIVIDE([Known Repeat Purchasers], [Known Purchasing Customers])
```

Net/gross/returns are additive over disjoint line partitions. Distinct invoices, customers, AOV, repeat rate, and return ratios are **not additive**. Do not sum country-level distinct counts to manufacture a global total. A cancellation's negative amount is already in net revenue; subtracting it again would double count. Returns-to-gross is an amount ratio, not a probability of an order being returned.

### Prior month and monthly purchaser retention

The following require the completed, marked `dim_date` and a single `YearMonth` in context. They compare purchasers in consecutive calendar months **within the current country/product scope**. They are not acquisition-cohort retention, which the Python/SQL cohort outputs define separately.

```dax
Prior Month Net Revenue =
CALCULATE([Net Revenue], DATEADD(dim_date[date], -1, MONTH))

Net Revenue MoM =
IF(
    HASONEVALUE(dim_date[YearMonth]),
    DIVIDE([Net Revenue] - [Prior Month Net Revenue], ABS([Prior Month Net Revenue]))
)

Monthly Purchaser Retention =
VAR CurrentPurchasers =
    CALCULATETABLE(
        VALUES(fact_sales[customer_key]),
        fact_sales[revenue] > 0,
        dim_customer[customer_id] <> "UNKNOWN"
    )
VAR PreviousPurchasers =
    CALCULATETABLE(
        VALUES(fact_sales[customer_key]),
        fact_sales[revenue] > 0,
        dim_customer[customer_id] <> "UNKNOWN",
        DATEADD(dim_date[date], -1, MONTH)
    )
RETURN
IF(
    HASONEVALUE(dim_date[YearMonth]),
    DIVIDE(COUNTROWS(INTERSECT(CurrentPurchasers, PreviousPurchasers)),
           COUNTROWS(PreviousPurchasers))
)
```

Use full calendar-month rows on these visuals, not a partial day selection. Suppress or annotate incomplete boundary months and the first observed month; no prior observed purchases does not establish true zero retention. For acquisition-cohort analysis, use the documented `cohort_retention.sql`/`cohorts.csv` results or implement a separately validated cohort model; do not relabel the consecutive-month measure.

## 5. Build report pages manually

1. **Executive:** cards for net, gross, returns, positive orders, positive-order AOV, and known repeat rate; net revenue by `dim_date[date]` or `YearMonth`; country share bar chart. Put source mode and actual source window in the subtitle.
2. **Sales:** monthly net/gross/returns trend, monthly AOV, and MoM table. State incomplete months explicitly. Sync date/country slicers across ordinary sales pages.
3. **Customer:** known purchasing/return-only customer distinctions, repeat rate by country, and consecutive-month retention. RFM/cluster labels are not in the five star CSVs; do not pretend they are fact columns. Build that optional view from a separately reviewed customer aggregate/model extension, or use Streamlit.
4. **Product:** top products by net revenue, returns magnitude, and returns-to-gross ratio. Add positive-line gross and volume for context; a high rate on tiny sales is not a robust priority.
5. **Geography:** ranked country bar/table with net and returns. A map is optional and requires checking geographic interpretation; ranking alone does not prove unmet demand.
6. **Forecast and quality:** the five star tables do not contain model errors, fitted forecasts, or rejection counts. Show links to the run's generated reports/Streamlit rather than inventing these fields. Additional imports would be a consciously expanded model, outside this five-table base.

Add definitions as tooltips, useful axis labels, accessible contrast, and a reset-filters bookmark. Do not display customer IDs or line-level exports in a public portfolio report. Save your manually created report locally only after validation; the repository supplies no fabricated PBIX artifact or screenshot.

## 6. Validate before presenting

- Compare imported fact row count, signed net, positive-line gross, and returns magnitude with the **same mode/run** `metrics.json` and PostgreSQL SQL totals.
- Reconcile `net = gross − returns` to four-decimal line precision with an explicit summation tolerance; do not demand binary-float bit equality.
- Verify all dimension FK matches and exact text-key preservation. Check no unexpected many-to-many relationship was inferred.
- On a single known customer, verify positive-invoice distinct counts and repeat classification. Verify an unknown customer affects money, not purchaser counts.
- On a cancellation document, verify revenue is negative once. Check a negative non-cancellation line remains a return.
- Test date/country/product filters, no-data selections, and total rows. Do not average row-level AOV/retention percentages to get totals.
- Confirm the calendar is contiguous, unique, non-null and marked. Verify previous-month calculations against SQL on a complete, interior pair of months.
- Document Desktop version, run provenance, manual validation results, and refresh configuration if you actually produce a PBIX. This guide does not imply that those checks have already happened.

## Sources

[2] https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-data-types
[3] https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-date-tables
