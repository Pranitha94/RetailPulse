"""Stable star keys and transactional full-snapshot PostgreSQL warehouse."""
from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd


def _key(value: str) -> int:
    return int(hashlib.sha256(value.encode()).hexdigest()[:15],16)


def star_schema(df: pd.DataFrame) -> dict[str,pd.DataFrame]:
    fact = df.copy()
    tables = {}
    for name,business,attributes in [('customer','customer_id',[]),('product','product_id',['description']),
                                      ('country','country',[])]:
        key = f'{name}_key'
        fact[key] = fact[business].map(lambda value:_key(str(value)))
        dim = fact.sort_values([business]+attributes).drop_duplicates(business)[[key,business]+attributes]
        if not dim[key].is_unique:
            raise ValueError(f'Surrogate key collision in {name}')
        tables[f'dim_{name}'] = dim.sort_values(key).reset_index(drop=True)
    dates = fact[['date_key','invoice_date']].copy()
    dates['date'] = dates.invoice_date.dt.normalize()
    dates['year'] = dates.date.dt.year
    dates['month'] = dates.date.dt.month
    dates['day_of_week'] = dates.date.dt.dayofweek
    tables['dim_date'] = dates.drop(columns='invoice_date').drop_duplicates('date_key').sort_values('date_key').reset_index(drop=True)
    columns = ['line_id','invoice','date_key','customer_key','product_key','country_key','invoice_date',
               'quantity','price','revenue','is_cancellation','is_return','source_sheet','source_row']
    tables['fact_sales'] = fact[columns].sort_values('line_id').reset_index(drop=True)
    return tables


def export_star(tables: dict[str,pd.DataFrame],directory: Path) -> None:
    directory.mkdir(parents=True,exist_ok=True)
    for name,table in tables.items():
        table.to_csv(directory/f'{name}.csv',index=False)


DDL = '''
CREATE SCHEMA IF NOT EXISTS retailpulse;
CREATE TABLE IF NOT EXISTS retailpulse.dim_customer(customer_key bigint PRIMARY KEY, customer_id text NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS retailpulse.dim_product(product_key bigint PRIMARY KEY, product_id text NOT NULL UNIQUE, description text NOT NULL);
CREATE TABLE IF NOT EXISTS retailpulse.dim_country(country_key bigint PRIMARY KEY, country text NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS retailpulse.dim_date(date_key integer PRIMARY KEY, date date NOT NULL UNIQUE, year integer NOT NULL, month integer NOT NULL, day_of_week integer NOT NULL);
CREATE TABLE IF NOT EXISTS retailpulse.fact_sales(
line_id text PRIMARY KEY, invoice text NOT NULL, date_key integer NOT NULL REFERENCES retailpulse.dim_date,
customer_key bigint NOT NULL REFERENCES retailpulse.dim_customer, product_key bigint NOT NULL REFERENCES retailpulse.dim_product,
country_key bigint NOT NULL REFERENCES retailpulse.dim_country, invoice_date timestamp NOT NULL,
quantity numeric NOT NULL CHECK(quantity<>0), price numeric NOT NULL CHECK(price>0), revenue numeric NOT NULL,
is_cancellation boolean NOT NULL, is_return boolean NOT NULL, source_sheet text NOT NULL, source_row bigint NOT NULL);
CREATE INDEX IF NOT EXISTS ix_fact_date ON retailpulse.fact_sales(date_key);
CREATE INDEX IF NOT EXISTS ix_fact_customer ON retailpulse.fact_sales(customer_key);
CREATE INDEX IF NOT EXISTS ix_fact_product ON retailpulse.fact_sales(product_key);
CREATE INDEX IF NOT EXISTS ix_fact_country ON retailpulse.fact_sales(country_key);
'''


def load_postgres(tables: dict[str,pd.DataFrame],url: str) -> None:
    """Atomic full snapshot replace, scoped ONLY to retailpulse schema.

    Transaction lock serializes loaders; readers see old or complete new snapshot.
    Never invoke against an unrelated retailpulse schema without a backup.
    """
    import psycopg
    from psycopg import sql
    with psycopg.connect(url) as connection:
        connection.execute("SELECT pg_advisory_xact_lock(72541419)")
        connection.execute(DDL)
        names = ['fact_sales','dim_customer','dim_product','dim_country','dim_date']
        # DELETE preserves deleted tuples for established MVCC snapshots;
        # TRUNCATE can make an older repeatable-read snapshot see zero rows.
        for name in names:
            connection.execute(sql.SQL('DELETE FROM {}').format(sql.Identifier('retailpulse', name)))
        for name in names[1:]+names[:1]:
            frame = tables[name]
            statement = sql.SQL('COPY {} ({}) FROM STDIN').format(sql.Identifier('retailpulse',name),
                        sql.SQL(',').join(sql.Identifier(column) for column in frame.columns))
            with connection.cursor().copy(statement) as copy:
                for row in frame.itertuples(index=False,name=None):
                    copy.write_row(row)
