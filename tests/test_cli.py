import json
from retailpulse.cli import main


def test_sample_cli_end_to_end_repeat_idempotence(tmp_path,capsys):
    output,reports = tmp_path/'data',tmp_path/'reports'
    args = ['run','--mode','sample','--output',str(output),'--reports',str(reports)]
    assert main(args)==0
    first = (output/'transactions.parquet').read_bytes()
    assert main(args)==0
    assert (output/'transactions.parquet').read_bytes()==first
    metrics = json.loads((reports/'metrics.json').read_text())
    assert metrics['mode']=='SYNTHETIC SAMPLE'
    assert metrics['quality']['clean_rows']>100
    assert metrics['forecast']['selected_model'] in {'holt_winters','seasonal_naive'}
    assert (output/'powerbi/fact_sales.csv').exists()
    assert (reports/'BUSINESS_INSIGHTS.md').exists()
    assert (output/'cohorts.csv').exists()
    assert 'SYNTHETIC' in capsys.readouterr().out


def test_cli_rejects_missing_file_argument(tmp_path,capsys):
    import pytest
    with pytest.raises(SystemExit):
        main(['run','--mode','file','--output',str(tmp_path)])
    assert 'requires --input' in capsys.readouterr().err
    assert not list(tmp_path.iterdir())
