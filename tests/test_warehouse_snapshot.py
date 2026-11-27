import os
from urllib.parse import urlsplit
import pytest
import psycopg
from retailpulse.etl import clean, sample_data
from retailpulse.warehouse import star_schema, load_postgres


@pytest.mark.postgres
def test_refresh_preserves_established_repeatable_read_snapshot():
    url = os.getenv('RETAILPULSE_DATABASE_URL')
    if not url or urlsplit(url).path != '/retailpulse_test':
        pytest.skip('Requires isolated retailpulse_test')
    raw = sample_data().iloc[:1].copy()
    raw['Invoice'], raw['Quantity'], raw['Price'] = 'SYNTH-1', 1, 10
    old, _, _ = clean(raw)
    load_postgres(star_schema(old), url)
    with psycopg.connect(url) as reader:
        reader.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        reader.execute('SELECT pg_current_snapshot()').fetchone()
        raw['Price'] = 20
        new, _, _ = clean(raw)
        load_postgres(star_schema(new), url)
        count, net = reader.execute('SELECT count(*),sum(revenue) FROM retailpulse.fact_sales').fetchone()
        assert count == 1
        assert float(net) == 10
    with psycopg.connect(url) as reader:
        assert float(reader.execute('SELECT sum(revenue) FROM retailpulse.fact_sales').fetchone()[0]) == 20
