# Business insights — actual UCI Online Retail II data

Source: UCI Online Retail II, DOI `10.24432/C5CG6D`, CC BY 4.0. Historical window: 2009-12-01 07:45:00 to 2011-12-09 12:50:00. Amounts are GBP. This report is **not based on the synthetic demo**.

## Revenue and customer behavior

| Measure | Actual result |
|---|---:|
| Raw lines | 1,067,371 |
| Accepted lines | 1,027,017 |
| Exact business duplicates removed | 34,335 |
| Invalid lines quarantined | 6,019 |
| Positive-line gross | £20,476,260.45 |
| Returns magnitude | £1,462,797.75 |
| Signed net revenue | £19,013,462.70 |
| Positive purchase invoices | 40,077 |
| Positive-order AOV | £510.92 |
| Known positive purchasers | 5,878 |
| Repeat purchase rate among known purchasers | 72.39% |
| Countries / distinct product codes | 43 / 4,931 |

- The United Kingdom contributes **84.91%** of net revenue. Monitor geographic concentration; this does not prove that expansion elsewhere is commercially attractive.
- Negative lines amount to **7.14%** of positive-line gross. Investigate products with material return amounts and sufficient sales volume; do not interpret this as the percentage of same-period orders refunded.
- **229,202 accepted lines (22.32%)** lack a customer identity. Keep their revenue, but do not fabricate customers or include them in cohort/RFM denominators. Identity completeness limits customer conclusions.
- Product rankings include non-merchandise codes such as DOT/POST. The source lacks a trusted product-category taxonomy; investigate these codes before recommending merchandise actions.
- No costs, profit, inventory, causal campaign uplift or genuine churn labels are present. None are inferred here.

## Segmentation comparison

Both methods fit standardized log-transformed positive-purchase recency/frequency/monetary values for **5,878 known purchasers** with four clusters. Silhouette uses the same reproducible maximum-2,000-customer evaluation sample.

| Algorithm | Silhouette |
|---|---:|
| KMeans | 0.3641 |
| Agglomerative | 0.3307 |

KMeans has the higher internal score in this run. This is not evidence of causal marketing uplift or externally validated customer classes. Business rule RFM labels are separate from unsupervised cluster IDs.

## Forecasting: honest holdout results

Daily calendar series: **739 observations**. Training ends 2011-10-14; validation is 2011-10-15–2011-11-11; final untouched test is 2011-11-12–2011-12-09. Future dates are historical-source continuations, not forecasts from the current year.

| Model | Validation MAE (GBP/day) | Final-test MAE (GBP/day) | Final-test RMSE | Final-test WAPE |
|---|---:|---:|---:|---:|
| seasonal_naive | £13,091.91 | £10,880.10 | £14,453.91 | 22.77% |
| holt_winters | £12,306.57 | £13,590.86 | £18,115.20 | 28.44% |

**Holt–Winters was selected using validation MAE, but its final-test MAE was 24.91% worse than seasonal naive.** Do not claim forecast improvement. Preserve this result rather than tuning on the test set. The evidence supports further rolling-origin evaluation and investigation of changing seasonal behavior, not immediate production deployment.

Missing calendar dates were filled with zero; missing trading versus missing collection cannot be distinguished. The final source day is partial. These boundary/collection assumptions and the single fixed holdout limit generalization.

## Reproduction and evidence

Run the UCI CLI from README, then inspect generated `reports/uci/metrics.json`, the SQL collection, and `reports/MEASURED_RESULTS.json`. PostgreSQL and Power BI fact exports were reconciled separately; see `reports/VERIFICATION.md`. The source license and cleaning policy are in `docs/DATA_SOURCE.md` and `docs/DATA_DICTIONARY.md`.
