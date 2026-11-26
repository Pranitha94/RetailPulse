import os
import pandas as pd
import pytest
from retailpulse.etl import clean,sample_data
from retailpulse.warehouse import star_schema,export_star,load_postgres


def test_star_keys_stable_and_export_relationships(tmp_path):
    df,_,_ = clean(sample_data())
    tables = star_schema(df)
    assert set(tables)=={'fact_sales','dim_customer','dim_product','dim_date','dim_country'}
    fact = tables['fact_sales']
    assert fact.line_id.is_unique
    for dimension,key in [('customer','customer_key'),('product','product_key'),('country','country_key'),('date','date_key')]:
        assert set(fact[key]) <= set(tables['dim_'+dimension][key])
    shuffled = star_schema(df.sample(frac=1,random_state=1))
    for name in tables:
        pd.testing.assert_frame_equal(tables[name],shuffled[name])
    export_star(tables,tmp_path)
    assert len(pd.read_csv(tmp_path/'fact_sales.csv'))==len(df)


@pytest.mark.postgres
def test_real_postgres_repeat_load_and_sql():
    url = os.getenv('RETAILPULSE_DATABASE_URL')
    if not url:
        pytest.skip('Set RETAILPULSE_DATABASE_URL for isolated PostgreSQL integration')
    import psycopg
    from pathlib import Path
    df,_,_ = clean(sample_data())
    tables = star_schema(df)
    load_postgres(tables,url)
    load_postgres(tables,url)
    with psycopg.connect(url) as connection:
        rows,net = connection.execute('SELECT count(*),sum(revenue) FROM retailpulse.fact_sales').fetchone()
        assert rows == len(df)
        assert float(net) == pytest.approx(df.revenue.sum(), abs=0.0001, rel=0)
        for path in Path('sql/analytics').glob('*.sql'):
            result = connection.execute(path.read_text()).fetchall()
            assert result, path.name
        monthly = connection.execute(Path('sql/analytics/monthly_revenue.sql').read_text()).fetchall()
        expected = df.groupby([df.invoice_date.dt.year, df.invoice_date.dt.month]).revenue.sum()
        for year, month, net_revenue, _ in monthly:
            assert float(net_revenue) == pytest.approx(expected.loc[year, month], abs=0.0001, rel=0)


@pytest.mark.postgres
@pytest.mark.parametrize(('late_customer', 'late_quantity'), [('A', -1), ('UNKNOWN', 1), ('UNKNOWN', -1)])
def test_postgres_cohort_observation_matches_pandas(late_customer, late_quantity):
    from pathlib import Path
    from urllib.parse import urlsplit
    import psycopg
    from retailpulse.analytics import cohorts

    url = os.getenv('RETAILPULSE_DATABASE_URL')
    if not url:
        pytest.skip('Set RETAILPULSE_DATABASE_URL for isolated PostgreSQL integration')
    if urlsplit(url).path != '/retailpulse_test':
        pytest.skip('Cohort regression replaces only the dedicated retailpulse_test database')
    raw = pd.DataFrame({'Invoice': ['1', '2'], 'StockCode': ['=1+1'] * 2,
        'Description': ['Synthetic'] * 2, 'Quantity': [1, late_quantity],
        'InvoiceDate': ['2011-01-01', '2011-03-01'], 'Price': [10] * 2,
        'Customer ID': ['A', late_customer], 'Country': ['UK'] * 2})
    frame, _, _ = clean(raw)
    query = (Path(__file__).resolve().parents[1] / 'sql/analytics/cohort_retention.sql').read_text()
    for selected in [frame, frame.iloc[:1]]:
        load_postgres(star_schema(selected), url)
        with psycopg.connect(url) as connection:
            rows = connection.execute(query).fetchall()
            assert connection.execute('SELECT product_id FROM retailpulse.dim_product').fetchone()[0] == '=1+1'
        expected = cohorts(selected)
        assert [row[2] for row in rows] == expected.period.tolist()
        assert [float(row[5]) for row in rows] == expected.retention.tolist()
        assert [str(row[0])[:7] for row in rows] == expected.cohort.tolist()
        assert [row[3] for row in rows] == expected.active_customers.tolist()
        assert [row[4] for row in rows] == expected.cohort_size.tolist()


@pytest.mark.postgres
def test_failed_snapshot_rolls_back_previous_warehouse():
    url = os.getenv('RETAILPULSE_DATABASE_URL')
    if not url:
        pytest.skip('Set RETAILPULSE_DATABASE_URL for isolated PostgreSQL integration')
    import psycopg
    df, _, _ = clean(sample_data().iloc[:40])
    tables = star_schema(df)
    load_postgres(tables, url)
    broken = {name: frame.copy() for name, frame in tables.items()}
    broken['fact_sales'].loc[0, 'price'] = -1
    with pytest.raises(psycopg.errors.CheckViolation):
        load_postgres(broken, url)
    with psycopg.connect(url) as connection:
        count, net = connection.execute('SELECT count(*), sum(revenue) FROM retailpulse.fact_sales').fetchone()
        assert count == len(df)
        assert float(net) == pytest.approx(df.revenue.sum(), abs=0.0001, rel=0)
