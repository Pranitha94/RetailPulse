"""Dashboard acceptance tests exercise the actual Streamlit entry point."""

from pathlib import Path

import pytest
import pandas as pd

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def test_executive_renders_real_sample_metrics(monkeypatch):
    monkeypatch.setenv("RETAILPULSE_DATA_DIR", str(ROOT / "data/processed/sample"))
    assert (ROOT / "app.py").exists(), "The dashboard entry point must exist"
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not app.exception
    assert app.title[0].value == "Executive overview"
    assert any("SYNTHETIC SAMPLE" in item.value for item in app.caption)
    assert any(metric.label == "Net revenue" for metric in app.metric)


@pytest.mark.parametrize(
    "page", ["Executive overview", "Sales", "Customers", "Products", "Geography", "Forecast", "Data quality"]
)
def test_all_pages_render_and_export_without_identifiers(monkeypatch, page):
    monkeypatch.setenv("RETAILPULSE_DATA_DIR", str(ROOT / "data/processed/sample"))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.sidebar.radio(key="page").set_value(page).run()
    assert not app.exception
    assert app.title[0].value == page
    assert len(app.get("plotly_chart")) >= 1
    assert len(app.get("download_button")) >= 1
    for table in app.dataframe:
        assert not {"customer_id", "invoice", "line_id", "source_row"} & set(table.value.columns)


@pytest.mark.parametrize(
    "page", ["Executive overview", "Sales", "Customers", "Products", "Geography", "Forecast", "Data quality"]
)
def test_every_page_handles_empty_country_filters(monkeypatch, page):
    monkeypatch.setenv("RETAILPULSE_DATA_DIR", str(ROOT / "data/processed/sample"))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.sidebar.radio(key="page").set_value(page)
    app.sidebar.multiselect(key="countries").set_value([]).run()
    assert not app.exception
    if page == "Forecast":
        assert any("do NOT apply" in warning.value for warning in app.warning)
        assert len(app.get("plotly_chart")) == 2
    else:
        assert any("No transactions match" in item.value for item in app.info)
    if page == "Data quality":
        assert any("GLOBAL" in item.value for item in app.warning)
        assert app.dataframe[0].value["count"].sum() == 0


def test_country_and_date_filters_drive_exact_kpis(monkeypatch):
    from retailpulse.analytics import kpis

    monkeypatch.setenv("RETAILPULSE_DATA_DIR", str(ROOT / "data/processed/sample"))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    start, end = pd.Timestamp("2010-02-01").date(), pd.Timestamp("2010-02-14").date()
    app.sidebar.date_input(key="dates").set_value((start, end))
    app.sidebar.multiselect(key="countries").set_value(["France"]).run()
    assert not app.exception
    transactions = pd.read_parquet(ROOT / "data/processed/sample/transactions.parquet")
    expected = transactions.loc[
        transactions.country.eq("France")
        & transactions.invoice_date.dt.normalize().between(pd.Timestamp(start), pd.Timestamp(end))
    ]
    assert {item.label: item.value for item in app.metric}[
        "Net revenue"
    ] == f"£{kpis(expected)['net_revenue']:,.2f}"
    app.sidebar.radio(key="page").set_value("Customers").run()
    assert not app.exception
    from retailpulse.analytics import rfm, cohorts

    segments = app.dataframe[0].value
    actual_rfm = rfm(expected, pd.Timestamp(end) + pd.Timedelta(days=1))
    assert segments.customers.sum() == len(actual_rfm)
    assert segments.gross_purchase_spend.sum() == pytest.approx(actual_rfm.monetary.sum())
    assert set(cohorts(expected).cohort) == {"2010-02"}
    assert any("2010-02-15" in item.value for item in app.caption)


def test_missing_external_snapshot_never_generates_sample(monkeypatch, tmp_path):
    monkeypatch.setenv("RETAILPULSE_DATA_DIR", str(tmp_path / "missing"))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not app.exception
    assert any("Unable to load snapshot" in item.value for item in app.error)
    assert not (tmp_path / "missing").exists()


def test_empty_snapshot_has_actionable_error(monkeypatch, tmp_path):
    transactions = pd.read_parquet(ROOT / "data/processed/sample/transactions.parquet").iloc[:0]
    transactions.to_parquet(tmp_path / "transactions.parquet", index=False)
    (tmp_path / "manifest.json").write_text('{"mode":"EMPTY TEST SNAPSHOT"}')
    monkeypatch.setenv("RETAILPULSE_DATA_DIR", str(tmp_path))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not app.exception
    assert any("snapshot contains no transactions" in item.value.lower() for item in app.error)


def test_exports_reject_record_level_identifiers():
    from retailpulse.dashboard import export_table

    with pytest.raises(ValueError, match="identifiers"):
        export_table(pd.DataFrame({"customer_id": ["secret"]}), "unsafe", "TEST", "selected")


def test_export_contains_exact_values_and_explicit_source(monkeypatch):
    import io
    from retailpulse import dashboard

    captured = {}

    def capture_button(label, data, **kwargs):
        captured.update(data=data, **kwargs)

    monkeypatch.setattr(dashboard.st, "download_button", capture_button)
    frame = pd.DataFrame({"country": ["France"], "net_revenue": [123.45]})
    dashboard.export_table(frame, "country_performance", "SYNTHETIC SAMPLE", "SELECTED France")
    exported = pd.read_csv(io.BytesIO(captured["data"]))
    assert exported.net_revenue.tolist() == [123.45]
    assert exported.source.tolist() == ["SYNTHETIC SAMPLE"]
    assert exported.scope.tolist() == ["SELECTED France"]
    assert exported.currency.tolist() == ["GBP"]
    assert captured["mime"] == "text/csv"
    assert list(frame.columns) == ["country", "net_revenue"]


@pytest.mark.parametrize("label", ["=1+1", "+SUM(1,1)", "-1+1", "@SUM(1,1)", " \t\r\n=1+1", "\x00\x1f+1", "＝1+1", "＋1", "－1", "＠SUM(1,1)", '\t=HYPERLINK("x,y")'])
def test_export_neutralizes_formula_labels_without_mutating_input(monkeypatch, label):
    import csv
    import io
    from retailpulse import dashboard

    captured = {}
    monkeypatch.setattr(dashboard.st, "download_button", lambda label, data, **kw: captured.update(data=data))
    frame = pd.DataFrame({"product_id": [label], "country": [label], "net_revenue": [-10.5]})
    original = frame.copy(deep=True)
    dashboard.export_table(frame, "aggregate", label, label)
    row = next(csv.DictReader(io.StringIO(captured["data"].decode("utf-8-sig"))))
    for column in ["product_id", "country", "source", "scope"]:
        assert row[column] == "'" + label.replace("\x00", "")
    assert row["net_revenue"] == "-10.5"
    pd.testing.assert_frame_equal(frame, original)


def test_cache_tracks_snapshot_changes_and_does_not_leak_mutations(tmp_path):
    from retailpulse.dashboard import load_snapshot, snapshot_signature

    (tmp_path / "manifest.json").write_text('{"mode":"CACHE TEST"}')
    original = pd.read_parquet(ROOT / "data/processed/sample/transactions.parquet").head(2)
    original.to_parquet(tmp_path / "transactions.parquet", index=False)
    signature = snapshot_signature(tmp_path)
    first, _ = load_snapshot(str(tmp_path), signature)
    first.loc[:, "revenue"] = 0
    second, _ = load_snapshot(str(tmp_path), signature)
    assert second.revenue.sum() == original.revenue.sum()
    original.loc[:, "revenue"] = 123
    original.to_parquet(tmp_path / "transactions.parquet", index=False)
    assert snapshot_signature(tmp_path) != signature
    changed, _ = load_snapshot(str(tmp_path), snapshot_signature(tmp_path))
    assert changed.revenue.tolist() == [123, 123]


def test_customer_page_handles_returns_only_and_unknown_ids(monkeypatch, tmp_path):
    import json

    original = pd.read_parquet(ROOT / "data/processed/sample/transactions.parquet")
    original = original.loc[original.revenue.lt(0)].head(5).copy()
    original["customer_id"] = "UNKNOWN"
    original.to_parquet(tmp_path / "transactions.parquet", index=False)
    (tmp_path / 'manifest.json').write_text(json.dumps({
        'mode': 'SYNTHETIC RETURNS-ONLY FIXTURE',
        'metrics': {'quality': {'clean_rows': len(original),
                                'net_revenue': float(original.revenue.sum())}}}))
    monkeypatch.setenv("RETAILPULSE_DATA_DIR", str(tmp_path))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.sidebar.radio(key="page").set_value("Customers").run()
    assert not app.exception
    assert any("No known positive purchasers" in item.value for item in app.info)


def test_forecast_unavailable_is_explained_without_fake_charts(monkeypatch, tmp_path):
    import json

    original = pd.read_parquet(ROOT / "data/processed/sample/transactions.parquet").head(5)
    original.to_parquet(tmp_path / "transactions.parquet", index=False)
    (tmp_path / "manifest.json").write_text(
        json.dumps(
            {
                "mode": "SYNTHETIC TEST",
                "metrics": {"forecast": {"unavailable": "At least 84 daily observations required"}},
            }
        )
    )
    monkeypatch.setenv("RETAILPULSE_DATA_DIR", str(tmp_path))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.sidebar.radio(key="page").set_value("Forecast").run()
    assert not app.exception
    assert any("84 daily observations" in item.value for item in app.info)
    assert not app.get("plotly_chart")


def test_default_sample_generated_once_only_when_missing(monkeypatch, tmp_path):

    monkeypatch.delenv("RETAILPULSE_DATA_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not app.exception
    assert any("SYNTHETIC SAMPLE" in item.value for item in app.caption)
    artifact = tmp_path / "data/processed/sample/transactions.parquet"
    before = artifact.stat().st_mtime_ns
    app.run()
    assert not app.exception
    assert artifact.stat().st_mtime_ns == before
