import json
import pandas as pd
import pytest
from retailpulse import cli, dashboard
from retailpulse.etl import sample_data


def test_reader_rejects_replaced_transaction_bytes(monkeypatch, tmp_path):
    output, reports = tmp_path / 'data', tmp_path / 'reports'
    monkeypatch.setattr(cli, 'sample_data', lambda: sample_data().iloc[:2])
    cli.run_pipeline('sample', output, reports)
    changed = pd.read_parquet(output / 'transactions.parquet')
    changed['description'] = 'Changed fixture with unchanged financial totals'
    changed.to_parquet(output / 'transactions.parquet', index=False)
    with pytest.raises(ValueError, match='integrity'):
        dashboard.load_snapshot(str(output), dashboard.snapshot_signature(output))


def test_legacy_reader_rejects_inconsistent_manifest(monkeypatch, tmp_path):
    output, reports = tmp_path / 'data', tmp_path / 'reports'
    monkeypatch.setattr(cli, 'sample_data', lambda: sample_data().iloc[:2])
    cli.run_pipeline('sample', output, reports)
    manifest = json.loads((output / 'manifest.json').read_text())
    manifest.pop('version')
    manifest.pop('artifacts')
    manifest['metrics']['quality']['clean_rows'] = 100
    (output / 'manifest.json').write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='reconciliation'):
        dashboard.load_snapshot(str(output), dashboard.snapshot_signature(output))


def test_forecast_reader_uses_the_expected_snapshot_hashes(tmp_path):
    import hashlib
    payload = b'date,net_revenue\n2011-01-01,10\n'
    (tmp_path / 'daily.csv').write_bytes(payload)
    hashes = {'daily.csv': hashlib.sha256(payload).hexdigest()}
    result = dashboard.load_forecast(str(tmp_path), dashboard.snapshot_signature(tmp_path), hashes)
    assert result['daily'].net_revenue.tolist() == [10]
    (tmp_path / 'daily.csv').write_bytes(payload.replace(b',10', b',20'))
    with pytest.raises(ValueError, match='integrity'):
        dashboard.load_forecast(str(tmp_path), dashboard.snapshot_signature(tmp_path), hashes)


def test_single_observation_is_visible_in_line_chart(monkeypatch):
    import plotly.express as px
    captured = []
    monkeypatch.setattr(dashboard.st, 'plotly_chart', lambda figure, **kwargs: captured.append(figure))
    dashboard.chart(px.line(pd.DataFrame({'date': ['2011-01-01'], 'value': [10]}), x='date', y='value'))
    assert 'markers' in captured[0].data[0].mode
