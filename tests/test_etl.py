import pandas as pd
import pytest
from retailpulse.etl import clean, sample_data, ingest


def test_clean_preserves_returns_and_unknown_revenue():
    raw = pd.DataFrame({'Invoice':['1','C2','C3','4','5','6'], 'StockCode':['A']*6,
      'Description':[None]*6,'Quantity':[2,-1,1,1,0,1], 'InvoiceDate':['2011-01-01']*6,
      'Price':[10,10,10,10,10,-1], 'Customer ID':[1,1,1,None,1,1], 'Country':['UK']*6})
    result, quarantine, report = clean(raw)
    assert result.revenue.tolist() == [20,-10,-10,10]
    assert report['cancellation_positive_quantity'] == 1
    assert report['unknown_customer_rows'] == 1
    assert len(quarantine) == 2
    assert result.customer_id.iloc[-1] == 'UNKNOWN'
    assert report['net_revenue'] == 10


def test_sample_reproducible_and_duplicate_policy():
    raw = sample_data()
    a, _, q = clean(pd.concat([raw,raw.iloc[:1]],ignore_index=True))
    b, _, _ = clean(sample_data())
    assert len(a) == len(b)
    assert q['duplicate_rows'] >= 1
    pd.testing.assert_frame_equal(a,b)


def test_distinct_raw_lines_survive_cancellation_normalization():
    raw = pd.DataFrame({'Invoice':['C1','C1'], 'StockCode':['A','A'],
        'Description':['Product','Product'], 'Quantity':[1,-1],
        'InvoiceDate':['2011-01-01','2011-01-01'], 'Price':[10,10],
        'Customer ID':[1,1], 'Country':['UK','UK']})
    result, _, report = clean(raw)
    assert report['duplicate_rows'] == 0
    assert result.line_id.is_unique, 'Normalization must not collapse distinct retained source lines'
    assert result.revenue.sum() == -20


def test_blank_customer_and_country_are_unknown_not_real_segments():
    raw = sample_data().iloc[:1].copy()
    raw['Customer ID'] = '   '
    raw['Country'] = ''
    result, _, report = clean(raw)
    assert result.customer_id.iloc[0] == 'UNKNOWN'
    assert result.country.iloc[0] == 'Unknown'
    assert report['unknown_customer_rows'] == 1


def test_csv_identifiers_keep_leading_zeroes(tmp_path):
    path = tmp_path / 'retail.csv'
    path.write_text('Invoice,StockCode,Description,Quantity,InvoiceDate,Price,Customer ID,Country\n001,002,Product,1,2011-01-01,10,003,UK\n')
    result, _, _ = clean(ingest(path))
    assert result.invoice.iloc[0] == '001'
    assert result.product_id.iloc[0] == '002'
    assert result.customer_id.iloc[0] == '003'


def test_quarantine_mixed_excel_values_can_be_exported(tmp_path):
    raw = sample_data().iloc[:3].copy()
    raw['Price'] = 0
    raw['Description'] = ['bad row', 123, None]
    raw['Customer ID'] = [123.0, 'UNKNOWN', None]
    _, quarantine, _ = clean(raw)
    path = tmp_path / 'quarantine.parquet'
    quarantine.to_parquet(path, index=False)
    assert len(pd.read_parquet(path)) == 3


def test_clean_mixed_valid_date_formats_preserves_return_and_rejects_invalid():
    raw = pd.DataFrame({'Invoice': ['1', 'C2', '3'], 'StockCode': ['=1+1'] * 3,
        'Description': ['Synthetic'] * 3, 'Quantity': [1, 1, 1],
        'InvoiceDate': ['2011-01-01', '2011-01-02 10:00:00', 'not-a-date'],
        'Price': [10] * 3, 'Customer ID': ['1'] * 3, 'Country': ['UK'] * 3})
    result, quarantine, report = clean(raw)
    assert result.revenue.tolist() == [10, -10]
    assert result.product_id.tolist() == ['=1+1', '=1+1']
    assert result.invoice_date.tolist() == [pd.Timestamp('2011-01-01'), pd.Timestamp('2011-01-02 10:00:00')]
    assert len(quarantine) == 1
    assert report['net_revenue'] == 0
    assert report['raw_rows'] == report['clean_rows'] + report['quarantined_rows'] + report['duplicate_rows']


@pytest.mark.parametrize(('quantity', 'price'), [(1e308, 10), (1e305, 1)])
@pytest.mark.parametrize('keep_normal', [False, True])
def test_nonfinite_computed_revenue_is_quarantined(quantity, price, keep_normal, tmp_path):
    import json
    import numpy as np
    from retailpulse.etl import write_json

    raw = pd.DataFrame({'Invoice': ['1', 'C2'], 'StockCode': ['A'] * 2,
        'Description': ['Synthetic'] * 2, 'Quantity': [quantity, 1],
        'InvoiceDate': ['2011-01-01'] * 2, 'Price': [price, 10],
        'Customer ID': ['A'] * 2, 'Country': ['UK'] * 2})
    if not keep_normal:
        raw = raw.iloc[:1]
    result, quarantine, report = clean(raw)
    assert len(quarantine) == 1
    assert 'nonfinite' in quarantine.reason.iloc[0]
    assert result.revenue.tolist() == ([-10] if keep_normal else [])
    assert np.isfinite(result.revenue).all()
    assert report['net_revenue'] == (-10 if keep_normal else 0)
    assert report['net_revenue'] == report['gross_revenue'] - report['returns_value']
    assert report['raw_rows'] == report['clean_rows'] + report['quarantined_rows'] + report['duplicate_rows']
    write_json(tmp_path / 'quality.json', report)
    assert json.loads((tmp_path / 'quality.json').read_text()) == report


@pytest.mark.parametrize('sign', [1, -1])
def test_clean_rejects_nonfinite_aggregate_before_pipeline_publishes(sign, tmp_path):
    from retailpulse.cli import run_pipeline

    raw = pd.DataFrame({'Invoice': [str(i) for i in range(20000)], 'StockCode': 'A',
        'Description': 'Synthetic', 'Quantity': sign, 'InvoiceDate': '2011-01-01',
        'Price': 1e304, 'Customer ID': 'A', 'Country': 'UK'})
    path = tmp_path / 'synthetic.csv'
    raw.to_csv(path, index=False)
    output, reports = tmp_path / 'processed', tmp_path / 'reports'
    with pytest.raises(ValueError, match='Nonfinite aggregate revenue'):
        run_pipeline('file', output, reports, input_path=path)
    assert not list(output.glob('**/*'))
    assert not list(reports.glob('**/*'))


def test_integer_arithmetic_never_wraps_before_conversion():
    import numpy as np
    from retailpulse.etl import revenue_totals

    raw = sample_data().iloc[:2].copy()
    raw['Invoice'] = ['1', 'C2']
    raw['Quantity'] = np.array([2**62, -(2**63)], dtype=np.int64)
    raw['Price'] = np.array([4, 1], dtype=np.int64)
    result, quarantine, report = clean(raw)
    assert quarantine.empty
    assert result.quantity.tolist() == [float(2**62), -float(2**63)]
    assert result.revenue.tolist() == [float(2**64), -float(2**63)]
    assert report['net_revenue'] == float(2**63)
    totals = revenue_totals(pd.Series([2**62, 2**62], dtype='int64'))
    assert totals == {'net_revenue': float(2**63), 'gross_revenue': float(2**63),
                      'returns_value': 0.0}


def test_missing_columns_rejected():
    with pytest.raises(ValueError,match='Missing'):
        clean(pd.DataFrame({'a':[1]}))
