# RetailPulse dashboard design

## Surface and composition

**Monitor**, not a marketing page. The first viewport prioritizes a source/scoped-window label, four compact financial measures, and a wide revenue trajectory with a narrower country-exposure chart. The persistent sidebar holds seven destinations and the same date/country controls. There is no hero, decorative illustration, gradient, or unsupported business claim.

Seven views:

| View | Decision support | Scope |
| --- | --- | --- |
| Executive overview | Net/gross/returns, purchase invoices, revenue trajectory, country exposure, AOV and repeat rate | Selected dates and countries |
| Sales | Monthly/weekly/daily trend; explicit gross, returns and net; aggregate trend export | Selected dates and countries |
| Customers | Known purchasers, repeat rate, recomputed rule-based RFM segments and observed cohort retention | Selected dates and countries; global clustering diagnostics separately labeled |
| Products | Ranked net contribution and return magnitude; adjustable chart size in number of products | Selected dates and countries |
| Geography | Country contribution and return exposure; no invented location coordinates | Selected dates and countries |
| Forecast | Historical daily net, genuine future projection, untouched final holdout, validation/test errors and model choice | **Global source history**; sidebar filters do not apply |
| Data quality | Raw/duplicate/quarantine/clean reconciliation plus a selected-scope profile | Global reconciliation explicitly separated from filtered profile |

## Visual system

| Token | Value / rule |
| --- | --- |
| Accent | `#087F79` restrained teal; primary controls, revenue series, retention scale |
| Canvas | `#F5F7F8` |
| Sidebar | `#EAF0F1` |
| Primary ink | `#172B35` |
| Secondary ink | `#49616B` |
| Border | `#D4DFE2` |
| Secondary series | `#546E7A` slate |
| Returns series | `#B56A38` muted rust, always labeled |
| Typography | Segoe UI / Arial for headings and chart labels: familiar Windows analytical tooling; tabular numerals on KPIs |
| Heading scale | 2rem page title, 1.25rem section title, 1.05rem subsection |
| KPI scale | 1.65rem; compact bordered white surface, not monumental numbers |
| Corners | 5px; no decorative elevation or blur |
| Layout | Streamlit wide layout, 1480px content maximum, native responsive columns; chart height 330px |

Native Streamlit controls preserve keyboard interaction and visible labels. Plotly charts offer hover values, zoom, and native image export. Color is never the only encoding: series names, axes, tables, and captions describe the measures. Motion is not added. Streamlit's light theme is intentional; CSS selectors are a presentation enhancement, not a functional dependency. No external web-font dependency.

## Metric and scope contracts

- All money is GBP, with no conversion and no inferred profit, cost, stock, uplift, or customer lifetime value.
- Net revenue includes negative lines exactly once. Returns value is the positive magnitude of those negative lines. Gross purchases sum positive lines.
- Purchase invoices count distinct invoices containing positive revenue **inside the selection**. Positive-order AOV = selected positive-line gross / selected positive purchase invoice count.
- Known-customer repeat rate is the fraction of selected positive purchasers with more than one selected positive invoice. UNKNOWN customers retain their revenue but are excluded from RFM/cohorts.
- RFM is recomputed from filtered transactions, not a filtered precomputed customer table. Recency uses the selected end date plus one day. Monetary means selected gross purchase spend. Rule labels describe observations, not validated churn predictions.
- Cohort acquisition means first positive purchase observed **within the selected window/countries**, not first-ever acquisition. Only observable periods appear; zero observed activity and unobservable periods are distinct.
- Precomputed clustering diagnostics are explicitly global and expandable; they do not pretend to describe the filtered RFM population. The upstream silhouette sample cap is visible in its diagnostic table.
- Forecast artifacts are loaded from the **same directory and manifest** as transactions. Global scope is shown before charts and remains available even when the country selection is empty. Forecast dates follow the historical data, not today. Final-test errors do not select the model. No interval is fabricated.
- Data-quality reconciliation is global and includes a visible equality check. Selected-profile counts change with filters. Cancellation and return flags overlap and must not be added.
- Boundary days/weeks/months can be partial. No false like-for-like growth delta is displayed.

## Data, caching, and first run

Entry point: `app.py`; implementation: `src/retailpulse/dashboard.py`.

Default source is `<project>/data/processed/sample`. When its transaction artifact is missing, the existing `run_pipeline('sample', ...)` creates an explicitly labeled offline sample. It is not regenerated on every rerun. Set `RETAILPULSE_DATA_DIR` to an existing full-data or user-file processed directory to switch snapshots. A missing external directory produces an actionable error, never silently falls back to sample or triggers a network download.

Required artifacts are `transactions.parquet` and `manifest.json`. Forecast uses `daily.csv`, `backtest.csv`, and `future.csv`; unavailable/incomplete forecast artifacts produce explanations, not made-up values. Invalid timestamps, absent schema columns, and an empty source snapshot are rejected before date controls are built.

`st.cache_data` uses the resolved source path **and every snapshot artifact's name, nanosecond mtime and byte size** as cache inputs. Returned frames are private copies. Cache entries are bounded to four snapshots. Filters operate on copied frames; sessions do not mutate cached source data. Use completed snapshots; reading a pipeline directory while it is being rewritten is not an atomic-snapshot guarantee.

## Exports and privacy

Each nonempty page exposes real aggregate CSV downloads. Every export includes its exact source label, scope, and currency. Forecast and quality exports carry global scope where appropriate. Customer exports contain segment summaries and cohort aggregates, not customer-level RFM records. Tables and exports omit customer IDs, invoice IDs, source rows, and transaction hashes. The export helper rejects these record-level identifier columns. No raw quarantine records are exposed. Product codes are public product identifiers, not personal identifiers.

## Empty and exceptional states

- Empty countries/date selection: clear recovery guidance, no fabricated zero charts on filtered commercial views.
- Forecast: remains global and clearly labeled even with empty countries.
- Quality: global reconciliation remains available; selected profile correctly reports zero lines.
- One date selected: prompt for the second boundary, without throwing.
- No known positive purchasers: explanatory RFM/cohort state and safe empty aggregate export.
- Insufficient forecast history: show upstream reason and no fake forecast chart.
- Missing/empty/malformed snapshot: actionable load error rather than a traceback.

## Verification evidence

The original UI checks below used Python 3.10. The corrective audit uses Python 3.11 and updated dependencies; see AUDIT_REPORT.md for current acceptance.

Baseline, before dashboard changes:

```text
.venv/Scripts/python.exe -m pytest -q
11 passed, 1 skipped in 33.93s
```

TDD tracer bullets were executed, not just written:

1. Entry-point test RED: `1 failed in 3.03s` because `app.py` did not exist. First executive view GREEN: `1 passed in 28.03s`.
2. Seven-page/export acceptance RED: `1 failed, 1 deselected in 15.89s` because the executive export was absent. Seven views/exports GREEN: `8 passed in 48.10s`.
3. Empty-snapshot regression RED: `1 failed in 19.40s` from constructing a date widget with NaT. Added snapshot validation; focused suite GREEN: `18 passed in 54.69s`.
4. Privacy guard RED: `1 failed in 15.47s` because identifier-bearing exports did not raise. Added explicit rejection and aggregate CSV content tests.

Final focused verification:

```text
.venv/Scripts/python.exe -m ruff format app.py src/retailpulse/dashboard.py tests/test_dashboard.py
3 files reformatted

.venv/Scripts/python.exe -m ruff check app.py src/retailpulse/dashboard.py tests/test_dashboard.py
All checks passed!

.venv/Scripts/python.exe -m pytest tests/test_dashboard.py -q --basetemp "$TMPDIR/retailpulse-dashboard-tests"
........................                                                 [100%]
24 passed in 98.59s (0:01:38)
```

The absolute scratch-directory prefix in the recorded command is represented by `$TMPDIR` above to avoid publishing local user-profile paths.

Coverage includes AppTest on all seven pages and all seven empty-country states, exact filtered KPI/RFM assertions, missing external source, empty source, returns-only UNKNOWN customers, insufficient forecasts, source-labeled CSV payloads and privacy rejection, cache invalidation/copy isolation, and real first-run sample generation exactly once. Sample-dependent tests read the actual pipeline-generated artifacts, not invented production metrics.

A real Streamlit server was also launched on loopback port 8503; `/_stcore/health` returned `ok`. Browser inspection at 1440×1000 verified the executive view's rendered metrics, charts, navigation, filters and export control; the Customers view was opened as well. Screenshot publication is handled by the parent project task, not claimed here. Final integrated full-suite execution is likewise owned by the parent task.

## Design self-audit

Slop diagnostic: **0/10**. No gradient, default violet accent, feature-tile marketing grid, accent rails, blur, oversized monument stats, icon toppers, centered marketing stack, arbitrary typography, or wrong-surface hero. The KPI row is operational data with explicit definitions, not a three-feature promotional grid. Segoe UI is deliberately chosen for analytical-tool legibility. The remaining tradeoff is native Streamlit chrome and responsive behavior rather than a custom frontend shell; no separate frontend service is required.
