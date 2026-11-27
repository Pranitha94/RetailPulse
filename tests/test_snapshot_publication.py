"""Published data/report snapshots must survive failed refreshes intact."""

import pandas as pd
import pytest

from retailpulse import cli


def _raw(price=10):
    return pd.DataFrame({'Invoice': ['SYNTH-1'], 'StockCode': ['SYNTH-P'],
        'Description': ['Synthetic fixture'], 'Quantity': [1],
        'InvoiceDate': ['2011-01-01'], 'Price': [price],
        'Customer ID': ['SYNTH-C'], 'Country': ['Synthetic country']})


def _contents(*directories):
    return {(str(directory), str(path.relative_to(directory))): path.read_bytes()
            for directory in directories for path in directory.rglob('*') if path.is_file()}


@pytest.mark.parametrize('failure', ['clustering', 'database'])
def test_failed_refresh_preserves_complete_previous_snapshot(monkeypatch, tmp_path, failure):
    output, reports = tmp_path / 'data', tmp_path / 'reports'
    monkeypatch.setattr(cli, 'sample_data', lambda: _raw())
    cli.run_pipeline('sample', output, reports)
    before = _contents(output, reports)
    source = tmp_path / 'replacement.csv'
    _raw(20).to_csv(source, index=False)

    def fail(*args, **kwargs):
        raise RuntimeError('Injected ' + failure + ' failure')

    if failure == 'clustering':
        monkeypatch.setattr(cli, 'cluster_customers', fail)
    else:
        monkeypatch.setattr(cli, 'load_postgres', fail)
    with pytest.raises(RuntimeError, match='Injected'):
        cli.run_pipeline('file', output, reports, input_path=source,
                         database_url='postgresql://synthetic.invalid/test' if failure == 'database' else None)
    assert _contents(output, reports) == before
    assert pd.read_parquet(output / 'transactions.parquet').revenue.sum() == 10


def test_directory_promotion_failure_rolls_back_both_targets(monkeypatch, tmp_path):
    from retailpulse import snapshots
    output, reports = tmp_path / 'data', tmp_path / 'reports'
    monkeypatch.setattr(cli, 'sample_data', lambda: _raw())
    cli.run_pipeline('sample', output, reports)
    before = _contents(output, reports)
    monkeypatch.setattr(cli, 'sample_data', lambda: _raw(20))
    replace = snapshots.os.replace

    def fail_report_promotion(source, destination):
        if source.name.startswith('.reports.stage-') and destination == reports:
            raise OSError('Injected publication failure')
        return replace(source, destination)

    monkeypatch.setattr(snapshots.os, 'replace', fail_report_promotion)
    with pytest.raises(OSError, match='Injected publication'):
        cli.run_pipeline('sample', output, reports)
    assert _contents(output, reports) == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ['data', 'reports']


def test_destination_with_unrelated_files_is_never_overwritten(tmp_path):
    output, reports = tmp_path / 'data', tmp_path / 'reports'
    output.mkdir()
    note = output / 'unrelated.txt'
    note.write_text('Preserve this fixture')
    with pytest.raises(ValueError, match='unrelated'):
        cli.run_pipeline('sample', output, reports)
    assert note.read_text() == 'Preserve this fixture'
    assert not reports.exists()


def test_existing_writer_lease_is_not_deleted(tmp_path):
    output, reports = tmp_path / 'data', tmp_path / 'reports'
    lease = tmp_path / '.data.retailpulse.lock'
    lease.write_text('{"pid": 1, "token": "other-writer"}')
    with pytest.raises(RuntimeError, match='lease exists'):
        cli.run_pipeline('sample', output, reports)
    assert lease.exists()
    assert not output.exists()


def test_overlapping_destinations_rejected_before_any_write(tmp_path):
    with pytest.raises(ValueError, match='non-overlapping'):
        cli.run_pipeline('sample', tmp_path / 'data', tmp_path / 'data' / 'reports')
    assert not list(tmp_path.iterdir())
