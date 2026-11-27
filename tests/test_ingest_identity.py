"""Lossless source identifiers: text is not a number or an NA token."""
import pandas as pd
import pytest
from retailpulse.etl import clean, ingest


def _frame():
    return pd.DataFrame({'Invoice': ['001', '002', '003', '004'],
        'StockCode': ['NA', 'NULL', 'nan', '005'], 'Description': ['Synthetic'] * 4,
        'Quantity': [1] * 4, 'InvoiceDate': ['2011-01-01'] * 4, 'Price': [10] * 4,
        'Customer ID': ['001', '001.0', 'NULL', None], 'Country': ['NA'] * 4})


@pytest.mark.parametrize('suffix', ['.csv', '.xlsx'])
def test_source_text_identifiers_are_literal(tmp_path, suffix):
    path = tmp_path / ('synthetic' + suffix)
    raw = _frame()
    if suffix == '.csv':
        raw.to_csv(path, index=False)
    else:
        raw.to_excel(path, index=False)
    frame, quarantine, quality = clean(ingest(path))
    assert quarantine.empty
    assert frame.invoice.tolist() == raw.Invoice.tolist()
    assert frame.product_id.tolist() == raw.StockCode.tolist()
    assert frame.customer_id.tolist() == ['001', '001.0', 'NULL', 'UNKNOWN']
    assert frame.country.tolist() == ['NA'] * 4
    assert quality['net_revenue'] == 40


def test_numeric_excel_cells_canonicalize_without_rewriting_text(tmp_path):
    raw = _frame().iloc[:2].copy()
    raw['Customer ID'] = pd.Series([123.0, '123.0'], dtype=object)
    path = tmp_path / 'synthetic.xlsx'
    raw.to_excel(path, index=False)
    frame, _, _ = clean(ingest(path))
    assert frame.customer_id.tolist() == ['123', '123.0']


def test_excel_distinct_cell_types_have_unique_stable_line_ids(tmp_path):
    raw = pd.concat([_frame().iloc[:1]] * 2, ignore_index=True)
    raw['Description'] = pd.Series([10, '10'], dtype=object)
    path = tmp_path / 'synthetic.xlsx'
    raw.to_excel(path, index=False)
    source = ingest(path)
    frame, _, quality = clean(source)
    assert quality['duplicate_rows'] == 0
    assert len(frame) == 2
    assert frame.line_id.is_unique
    repeated, _, _ = clean(source)
    assert frame.line_id.tolist() == repeated.line_id.tolist()
