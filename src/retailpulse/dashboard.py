"""Decision-focused Streamlit monitor; all financial amounts are GBP."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from retailpulse.analytics import cohorts, kpis, rfm

# Runtime project root is explicit, independent of editable/noneditable installs.
# Launch from the project directory (Docker WORKDIR), or set this environment key.
def project_root() -> Path:
    return Path(os.getenv("RETAILPULSE_PROJECT_ROOT", str(Path.cwd()))).expanduser().resolve()

ACCENT = "#087F79"


def snapshot_signature(directory: Path) -> tuple:
    """Invalidate cached data when any snapshot artifact changes or disappears."""
    return tuple(
        (p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in sorted(directory.iterdir()) if p.is_file()
    )


@st.cache_data(show_spinner=False, max_entries=4)
def load_snapshot(directory: str, signature: tuple) -> tuple[pd.DataFrame, dict]:
    """Cache by absolute source AND file signature; callers receive private copies."""
    path = Path(directory)
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    payload = (path / 'transactions.parquet').read_bytes()
    if manifest.get('version', 1) >= 2:
        expected = manifest.get('artifacts', {}).get('transactions.parquet')
        if not expected or hashlib.sha256(payload).hexdigest() != expected:
            raise ValueError('Snapshot integrity check failed; refresh or rerun the source pipeline.')
    transactions = pd.read_parquet(io.BytesIO(payload))
    if transactions.empty:
        raise ValueError("Snapshot contains no transactions. Rerun the source pipeline.")
    required = {
        "invoice",
        "product_id",
        "quantity",
        "invoice_date",
        "customer_id",
        "country",
        "revenue",
        "is_return",
        "is_cancellation",
    }
    if missing := required - set(transactions.columns):
        raise ValueError(f"Snapshot is missing required columns: {sorted(missing)}")
    transactions["invoice_date"] = pd.to_datetime(transactions.invoice_date)
    if transactions.invoice_date.isna().any():
        raise ValueError("Snapshot contains invalid timestamps. Rerun the source pipeline.")
    recorded = manifest.get('metrics', {}).get('quality', {})
    if 'clean_rows' in recorded and recorded['clean_rows'] != len(transactions):
        raise ValueError('Snapshot row reconciliation failed; rerun the source pipeline.')
    if 'net_revenue' in recorded:
        measured = kpis(transactions)['net_revenue']
        if abs(measured - recorded['net_revenue']) > 0.0001:
            raise ValueError('Snapshot revenue reconciliation failed; rerun the source pipeline.')
    return transactions, manifest


def apply_filters(frame: pd.DataFrame, start, end, countries: list[str]) -> pd.DataFrame:
    dates = frame.invoice_date.dt.normalize()
    return frame.loc[
        dates.between(pd.Timestamp(start), pd.Timestamp(end)) & frame.country.isin(countries)
    ].copy()


def style() -> None:
    st.markdown(
        """<style>
    .stApp {background:#F5F7F8;color:#172B35;}
    [data-testid="stSidebar"] {background:#EAF0F1;border-right:1px solid #D4DFE2;}
    .block-container {padding-top:2.1rem;max-width:1480px;}
    h1,h2,h3 {font-family:"Segoe UI",Arial,sans-serif;letter-spacing:-.035em;}
    h1 {font-size:2rem!important;font-weight:650!important;}
    h2 {font-size:1.25rem!important;} h3 {font-size:1.05rem!important;}
    [data-testid="stMetric"] {background:white;border:1px solid #D4DFE2;
      padding:14px 16px;border-radius:5px;}
    [data-testid="stMetricValue"] {font-size:1.65rem;font-variant-numeric:tabular-nums;}
    [data-testid="stCaptionContainer"] {color:#49616B;}
    [data-testid="stDataFrame"] {border:1px solid #D4DFE2;border-radius:5px;}
    </style>""",
        unsafe_allow_html=True,
    )


def chart(figure) -> None:
    for trace in figure.data:
        if trace.type == 'scatter' and trace.x is not None and len(trace.x) == 1:
            trace.update(mode='lines+markers')
    figure.update_layout(
        template="plotly_white",
        height=330,
        margin=dict(l=8, r=8, t=25, b=10),
        font=dict(family="Segoe UI, Arial", color="#243B45"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=[ACCENT, "#546E7A", "#B56A38"],
        legend=dict(orientation="h", y=1.14),
        hovermode="x unified",
    )
    figure.update_xaxes(showgrid=False)
    figure.update_yaxes(gridcolor="#DDE5E8", zerolinecolor="#BBCBD0")
    st.plotly_chart(figure, width="stretch", config={"displaylogo": False})


def summary(frame: pd.DataFrame) -> None:
    values = kpis(frame)
    items = [
        ("Net revenue", f"£{values['net_revenue']:,.2f}"),
        ("Gross purchases", f"£{values['gross_revenue']:,.2f}"),
        ("Returns value", f"£{values['returns_value']:,.2f}"),
        ("Purchase invoices", f"{values['positive_orders']:,}"),
    ]
    for column, (label, value) in zip(st.columns(4), items):
        column.metric(label, value)
    st.caption(
        "GBP · Net = positive-line gross less negative-line returns. "
        "Purchase invoices = distinct invoices with positive revenue in the selected scope."
    )


def executive(frame: pd.DataFrame) -> None:
    summary(frame)
    left, right = st.columns([2, 1])
    with left:
        st.subheader("Revenue trajectory")
        monthly = frame.groupby(pd.Grouper(key="invoice_date", freq="MS")).revenue.sum().reset_index()
        chart(
            px.area(
                monthly,
                x="invoice_date",
                y="revenue",
                color_discrete_sequence=[ACCENT],
                labels={"invoice_date": "Month", "revenue": "Net revenue · GBP"},
            )
        )
        st.caption("Boundary months may be partial; no like-for-like growth is inferred.")
    with right:
        st.subheader("Country exposure")
        countries = frame.groupby("country").revenue.sum().nlargest(8).sort_values().reset_index()
        chart(
            px.bar(
                countries,
                x="revenue",
                y="country",
                orientation="h",
                color_discrete_sequence=[ACCENT],
                labels={"revenue": "Net revenue · GBP", "country": ""},
            )
        )
    st.subheader("Commercial readout")
    values = kpis(frame)
    st.write(
        f"Known transacting customers: **{values['customers']:,}** · "
        f"Positive-order AOV: **£{values['positive_order_aov']:,.2f}** · "
        f"Repeat purchase rate: **{values['repeat_purchase_rate']:.1%}**."
    )
    st.caption(
        "Repeat rate is the share of known purchasers with more than one distinct positive purchase invoice "
        "within this selection. No costs, profit, inventory or causal uplift are available."
    )


PAGES = ["Executive overview", "Sales", "Customers", "Products", "Geography", "Forecast", "Data quality"]


def export_table(frame: pd.DataFrame, name: str, source: str, scope: str) -> None:
    """Only call with aggregate tables; never export transaction/customer identities."""
    if {"customer_id", "invoice", "line_id", "source_row", "source_sheet"} & set(frame.columns):
        raise ValueError("Exports must be aggregate tables without record-level identifiers")
    output = frame.copy()
    output["source"] = source
    output["scope"] = scope
    output["currency"] = "GBP"
    # Initial spreadsheet import protection, not a save/reopen guarantee:
    # spreadsheet applications may strip escapes when re-saving CSV files.
    def spreadsheet_value(value):
        if not isinstance(value, str):
            return value
        value = value.replace("\x00", "")  # NUL is not portable in CSV readers.
        if re.match(r"^[\s\x00-\x1f\x7f]*[=+@＝＋－＠-]", value):
            return "'" + value
        return value

    output = output.map(spreadsheet_value)
    st.download_button(
        "Download " + name.replace("_", " ") + " CSV",
        output.to_csv(index=False, quoting=csv.QUOTE_ALL).encode("utf-8-sig"),
        file_name=f"retailpulse_{name}.csv",
        mime="text/csv",
        key=f"export_{name}",
    )


def revenue_by(frame: pd.DataFrame, dimension: str) -> pd.DataFrame:
    work = frame.assign(gross=frame.revenue.clip(lower=0), returns=-frame.revenue.clip(upper=0))
    return (
        work.groupby(dimension, observed=True)
        .agg(
            net_revenue=("revenue", "sum"),
            gross_purchases=("gross", "sum"),
            returns_value=("returns", "sum"),
            lines=("revenue", "size"),
        )
        .reset_index()
    )


def sales(frame: pd.DataFrame, source: str, scope: str) -> None:
    summary(frame)
    grain = st.selectbox("Trend granularity", ["Monthly", "Weekly", "Daily"])
    work = frame.copy()
    work["period"] = work.invoice_date.dt.to_period(
        {"Monthly": "M", "Weekly": "W", "Daily": "D"}[grain]
    ).dt.start_time
    trend = revenue_by(work, "period")
    st.subheader("Sales and returns over time")
    chart(
        px.line(
            trend,
            x="period",
            y=["net_revenue", "gross_purchases", "returns_value"],
            labels={"period": "Period starting", "value": "GBP", "variable": "Measure"},
            color_discrete_sequence=[ACCENT, "#546E7A", "#B56A38"],
        )
    )
    st.caption(
        "Returns are shown as a positive magnitude; net already includes the negative lines. "
        "First and last buckets may be partial. Cancellation flags and negative-quantity returns overlap."
    )
    values = kpis(frame)
    left, right = st.columns(2)
    left.metric("Positive-order AOV", f"£{values['positive_order_aov']:,.2f}")
    right.metric("All invoice documents", f"{values['orders']:,}")
    st.dataframe(trend, hide_index=True, width="stretch")
    export_table(trend, "sales_trend", source, scope)


def customer_tables(frame: pd.DataFrame, as_of: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    customers = rfm(frame, as_of=as_of)
    segments = (
        customers.groupby("segment")
        .agg(
            customers=("customer_id", "size"),
            median_recency_days=("recency", "median"),
            median_purchase_invoices=("frequency", "median"),
            gross_purchase_spend=("monetary", "sum"),
        )
        .reset_index()
    )
    return segments, cohorts(frame)


def customers_page(frame: pd.DataFrame, source: str, scope: str, as_of: pd.Timestamp, metrics: dict) -> None:
    values = kpis(frame)
    for column, (label, value) in zip(
        st.columns(3),
        [
            ("Known purchasers", f"{values['purchasing_customers']:,}"),
            ("Repeat purchase rate", f"{values['repeat_purchase_rate']:.1%}"),
            ("Unknown-customer lines", f"{frame.customer_id.eq('UNKNOWN').sum():,}"),
        ],
    ):
        column.metric(label, value)
    st.caption(
        f"RFM and cohorts are recomputed from the selected date/country scope. "
        f"Recency is measured at {as_of.date()} (selected end + one day). "
        "Positive purchases only; UNKNOWN IDs excluded. Monetary = gross spend, not lifetime value."
    )
    segments, retention = customer_tables(frame, as_of)
    if segments.empty:
        st.info("No known positive purchasers in this selection; RFM and cohorts are unavailable.")
    else:
        left, right = st.columns([1, 1.6])
        with left:
            st.subheader("RFM segments")
            chart(
                px.bar(
                    segments,
                    x="customers",
                    y="segment",
                    orientation="h",
                    color_discrete_sequence=[ACCENT],
                    labels={"segment": "", "customers": "Known purchasers"},
                )
            )
        with right:
            st.subheader("Observed cohort retention")
            matrix = retention.pivot(index="cohort", columns="period", values="retention")
            figure = px.imshow(
                matrix,
                aspect="auto",
                color_continuous_scale=["#F1F6F6", ACCENT],
                zmin=0,
                zmax=1,
                labels={
                    "x": "Months since first selected purchase",
                    "y": "Acquisition month",
                    "color": "Retention",
                },
            )
            figure.update_traces(
                hovertemplate="Cohort %{y}<br>Month %{x}<br>Retention %{z:.1%}<extra></extra>"
            )
            chart(figure)
        st.caption(
            "Acquisition = first positive purchase observed within this selection, not necessarily first-ever purchase. "
            "Zero means no observed return purchase; blank means the period is not yet observable."
        )
        st.dataframe(segments, hide_index=True, width="stretch")
        export_table(retention, "cohort_retention", source, scope)
    export_table(segments, "customer_segments", source, scope)
    with st.expander("Global clustering comparison — not filtered"):
        st.caption(
            "Precomputed on ALL source customers using standardized log-RFM. "
            "These cluster diagnostics do not change with filters; no personal customer records are displayed."
        )
        diagnostics = (
            pd.DataFrame.from_dict(metrics.get("clustering", {}), orient="index")
            .rename_axis("algorithm")
            .reset_index()
        )
        if diagnostics.empty:
            st.info("No clustering diagnostics available for this snapshot.")
        else:
            st.dataframe(diagnostics, hide_index=True, width="stretch")


def products_page(frame: pd.DataFrame, source: str, scope: str) -> None:
    ranking = revenue_by(frame, "product_id").sort_values("net_revenue", ascending=False)
    st.subheader("Product contribution")
    limit = st.slider("Products shown", 5, 30, 10)
    left, right = st.columns([1.6, 1])
    with left:
        chart(
            px.bar(
                ranking.head(limit).sort_values("net_revenue"),
                x="net_revenue",
                y="product_id",
                orientation="h",
                color_discrete_sequence=[ACCENT],
                labels={"net_revenue": "Net revenue · GBP", "product_id": "Product"},
            )
        )
    with right:
        st.subheader("Return exposure")
        chart(
            px.bar(
                ranking.nlargest(limit, "returns_value").sort_values("returns_value"),
                x="returns_value",
                y="product_id",
                orientation="h",
                color_discrete_sequence=["#B56A38"],
                labels={"returns_value": "Returns magnitude · GBP", "product_id": "Product"},
            )
        )
    st.caption(
        "Product codes are used instead of unverified descriptions. Returns may relate to purchases outside "
        "the selection; return ratios should not be interpreted as same-order refund rates."
    )
    st.dataframe(ranking, hide_index=True, width="stretch")
    export_table(ranking, "product_performance", source, scope)


def geography(frame: pd.DataFrame, source: str, scope: str) -> None:
    ranking = revenue_by(frame, "country").sort_values("net_revenue", ascending=False)
    st.subheader("Country contribution and concentration")
    chart(
        px.bar(
            ranking.head(20),
            x="country",
            y=["net_revenue", "returns_value"],
            barmode="group",
            color_discrete_sequence=[ACCENT, "#B56A38"],
            labels={"country": "", "value": "GBP", "variable": "Measure"},
        )
    )
    st.caption(
        "Country is the transaction country, not a delivery route or a geocoded location. "
        "Concentration describes exposure, not proof of untapped market opportunity. Top 20 shown; export contains all selected countries."
    )
    st.dataframe(ranking, hide_index=True, width="stretch")
    export_table(ranking, "country_performance", source, scope)


@st.cache_data(show_spinner=False, max_entries=4)
def load_forecast(directory: str, signature: tuple, expected_hashes: dict | None = None) -> dict[str, pd.DataFrame]:
    path = Path(directory)
    result = {}
    for name in ['daily', 'backtest', 'future']:
        filename = f'{name}.csv'
        if not (path / filename).exists():
            continue
        payload = (path / filename).read_bytes()
        if expected_hashes is not None and hashlib.sha256(payload).hexdigest() != expected_hashes.get(filename):
            raise ValueError('Forecast artifact integrity check failed; refresh or rerun the source pipeline.')
        result[name] = pd.read_csv(io.BytesIO(payload), parse_dates=['date'])
    return result


def forecast_page(directory: Path, source: str, metrics: dict, expected_hashes: dict | None = None) -> None:
    st.warning(
        "GLOBAL FORECAST · All countries and the entire source window. Sidebar date/country filters do NOT apply."
    )
    report = metrics.get("forecast", {})
    st.caption(f"Source: {source} · {metrics.get('date_min', '?')} → {metrics.get('date_max', '?')} · GBP")
    if report.get("unavailable") or not report.get("selected_model"):
        st.info("Forecast unavailable: " + report.get("unavailable", "No model report in this snapshot."))
        return
    try:
        artifacts = load_forecast(str(directory), snapshot_signature(directory), expected_hashes)
    except (OSError, ValueError, KeyError) as error:
        st.error(str(error))
        return
    if not all(name in artifacts for name in ["daily", "backtest", "future"]):
        st.info("Forecast artifacts are incomplete. Rerun the source pipeline; no forecast is fabricated.")
        return
    st.subheader("Daily history and genuine future forecast")
    daily, future, backtest = artifacts["daily"], artifacts["future"], artifacts["backtest"]
    history = daily.rename(columns={"net_revenue": "value"}).assign(series="Observed daily net")
    projection = future.rename(columns={"forecast": "value"}).assign(series="Future forecast")
    chart(
        px.line(
            pd.concat([history, projection]),
            x="date",
            y="value",
            color="series",
            color_discrete_sequence=["#546E7A", ACCENT],
            labels={"date": "Date", "value": "GBP", "series": ""},
        )
    )
    st.caption(
        "Historical dataset dates, not a forecast from today. Missing trading days are zero-filled. "
        "Boundary dates may be partial. No prediction interval is available."
    )
    left, right = st.columns(2)
    left.metric("Selected model", report["selected_model"].replace("_", " ").title())
    right.metric("Forecast horizon", f"{len(future)} days")
    st.subheader("Untouched final holdout")
    chart(
        px.line(
            backtest,
            x="date",
            y=[c for c in backtest.columns if c != "date"],
            labels={"date": "Held-out date", "value": "GBP", "variable": "Series"},
        )
    )
    evaluation = []
    for stage in ["validation", "test"]:
        for model, values in report.get(f"{stage}_metrics", {}).items():
            evaluation.append({"stage": stage, "model": model, **values})
    st.dataframe(pd.DataFrame(evaluation), hide_index=True, width="stretch")
    st.caption(
        f"Selection: {report.get('selection_rule', 'validation MAE')}. MAE/RMSE in GBP; WAPE is a fraction. "
        f"Training {report.get('train_start')}–{report.get('train_end')}; validation "
        f"{report.get('validation_start')}–{report.get('validation_end')}; final test "
        f"{report.get('test_start')}–{report.get('test_end')}. Test errors did not select the winner."
    )
    export_table(future, "global_future_forecast", source, "GLOBAL all countries, entire source history")
    export_table(backtest, "global_forecast_backtest", source, "GLOBAL final heldout test")


def quality_page(frame: pd.DataFrame, metrics: dict, source: str, scope: str) -> None:
    st.warning(
        "Pipeline reconciliation is GLOBAL across the entire source snapshot. It does not change with filters."
    )
    quality = metrics.get("quality", {})
    categories = ["raw_rows", "duplicate_rows", "quarantined_rows", "clean_rows"]
    if not all(name in quality for name in categories):
        st.info("No complete pipeline quality report available.")
        return
    for column, key in zip(st.columns(4), categories):
        column.metric(key.replace("_", " ").title(), f"{quality[key]:,}")
    reconciled = quality["raw_rows"] == sum(quality[k] for k in categories[1:])
    if reconciled:
        st.success("Rows reconcile: raw = exact duplicates removed + quarantined + clean.")
    else:
        st.error("Row reconciliation failed in the source manifest; investigate before using this snapshot.")
    counts = pd.DataFrame(
        {
            "disposition": ["Clean", "Duplicate removed", "Quarantined"],
            "rows": [quality["clean_rows"], quality["duplicate_rows"], quality["quarantined_rows"]],
        }
    )
    chart(px.bar(counts, x="rows", y="disposition", orientation="h", color_discrete_sequence=[ACCENT]))
    st.subheader("Selected-scope profile")
    profile = pd.DataFrame(
        {
            "measure": [
                "Clean lines",
                "Unknown customer lines",
                "Negative-quantity return lines",
                "Cancellation-flagged lines",
            ],
            "count": [
                len(frame),
                int(frame.customer_id.eq("UNKNOWN").sum()),
                int(frame.is_return.sum()),
                int(frame.is_cancellation.sum()),
            ],
        }
    )
    st.dataframe(profile, hide_index=True, width="stretch")
    st.caption(
        "Returns and cancellations overlap; do not add these counts. Unknown IDs remain in revenue "
        "but not RFM/cohorts. Exact business duplicates keep first occurrence. Invalid price, quantity, "
        "date or business key lines are quarantined. Cancellation quantity is normalized to −abs(quantity)."
    )
    st.caption(
        f"Global positive-quantity cancellations normalized: {quality.get('cancellation_positive_quantity', 'not recorded')}. "
        "Quarantined raw records and customer identifiers are deliberately not exposed."
    )
    export_table(pd.DataFrame([quality]), "global_quality_report", source, "GLOBAL entire source snapshot")
    export_table(profile, "selected_quality_profile", source, scope)


def main() -> None:
    st.set_page_config(page_title="RetailPulse | Monitor", layout="wide", initial_sidebar_state="expanded")
    style()
    st.sidebar.markdown("## RetailPulse")
    st.sidebar.caption("RETAIL INTELLIGENCE / MONITOR")
    root = project_root()
    default_data = root / "data/processed/sample"
    directory = Path(os.getenv("RETAILPULSE_DATA_DIR", str(default_data))).expanduser().resolve()
    try:
        if not (directory / "transactions.parquet").exists() and directory == default_data:
            from retailpulse.cli import run_pipeline

            with st.spinner("Preparing the labeled offline sample…"):
                run_pipeline("sample", directory, root / "reports/sample")
        transactions, manifest = load_snapshot(str(directory), snapshot_signature(directory))
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        st.error(f"Unable to load snapshot: {error}")
        st.info(
            "Run the RetailPulse pipeline first. RETAILPULSE_DATA_DIR must point to a processed snapshot directory."
        )
        st.stop()
    source = manifest.get("mode", "UNLABELED SOURCE")
    if manifest.get('version', 1) < 2:
        st.caption('Legacy snapshot: row/revenue checks only; rerun the pipeline to generate artifact integrity hashes.')
    st.sidebar.caption(f"SOURCE · {source}")
    st.sidebar.caption(str(directory))
    page = st.sidebar.radio("Workspace", PAGES, key="page")
    dates = transactions.invoice_date
    selected = st.sidebar.date_input(
        "Date range",
        value=(dates.min().date(), dates.max().date()),
        min_value=dates.min().date(),
        max_value=dates.max().date(),
        key="dates",
    )
    countries = st.sidebar.multiselect(
        "Countries",
        sorted(transactions.country.unique()),
        default=sorted(transactions.country.unique()),
        key="countries",
    )
    if len(selected) != 2:
        st.info("Select both a start and an end date to apply the date range.")
        st.stop()
    frame = apply_filters(transactions, selected[0], selected[1], countries)
    scope = f"SELECTED {selected[0]} to {selected[1]}; countries: {', '.join(countries) or 'none'}"
    metrics = manifest.get("metrics", {})
    st.title(page)
    st.caption(
        f"{source} · GBP · Selected scope: {selected[0]} → {selected[1]} · "
        f"{len(countries)} countries · {len(frame):,} cleaned lines"
    )
    st.divider()
    if page == "Forecast":
        forecast_page(directory, source, metrics,
                      manifest.get('artifacts', {}) if manifest.get('version', 1) >= 2 else None)
        return
    if frame.empty:
        st.info("No transactions match these filters. Choose another date range or at least one country.")
        if page != "Data quality":
            return
    if page == "Executive overview":
        executive(frame)
        export_table(
            revenue_by(frame.assign(date=frame.invoice_date.dt.normalize()), "date"),
            "daily_revenue",
            source,
            scope,
        )
    elif page == "Sales":
        sales(frame, source, scope)
    elif page == "Customers":
        customers_page(frame, source, scope, pd.Timestamp(selected[1]) + pd.Timedelta(days=1), metrics)
    elif page == "Products":
        products_page(frame, source, scope)
    elif page == "Geography":
        geography(frame, source, scope)
    elif page == "Data quality":
        quality_page(frame, metrics, source, scope)
