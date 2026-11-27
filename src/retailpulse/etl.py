"""Deterministic cleaning, source attribution, and reproducible ingestion."""
from __future__ import annotations

import hashlib
import json
import logging
import numbers
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

URL = 'https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip'
COLUMNS = {'Invoice':'invoice', 'StockCode':'product_id','Description':'description',
           'Quantity':'quantity','InvoiceDate':'invoice_date','Price':'price',
           'Customer ID':'customer_id','Country':'country'}


def sample_data(seed: int = 42) -> pd.DataFrame:
    """Offline SYNTHETIC data, never represented as UCI observations."""
    rng = np.random.default_rng(seed)
    rows = []
    for day in pd.date_range('2010-01-01', periods=365):
        for order in range(int(rng.integers(5,13))):
            customer = int(rng.integers(10000,10120))
            for line in range(int(rng.integers(1,4))):
                product = int(rng.integers(1,21))
                cancel = rng.random() < .06
                rows.append([('C' if cancel else '')+day.strftime('%Y%m%d')+f'-{order}',
                    f'P{product:03}',f'Synthetic product {product}',
                    -int(rng.integers(1,6)) if cancel else int(rng.integers(1,9)),
                    day + pd.Timedelta(hours=10),float(product*1.25),
                    customer if rng.random()>.04 else None,
                    rng.choice(['United Kingdom','France','Germany'],p=[.7,.15,.15])])
    return pd.DataFrame(rows,columns=COLUMNS)


def revenue_totals(revenue: pd.Series) -> dict[str, float]:
    """Float64 finances: rounded binary approximations, not exact decimal money.

    Convert before arithmetic so integer sums cannot wrap. Reject nonfinite
    lines and totals rather than publishing an overflowed result.
    """
    revenue = pd.to_numeric(revenue, errors='coerce').astype('float64')
    if not np.isfinite(revenue).all():
        raise ValueError('Nonfinite line revenue; clean or quarantine the input first')
    with np.errstate(over='ignore', invalid='ignore'):
        totals = {'net_revenue': float(revenue.sum()),
                  'gross_revenue': float(revenue.loc[revenue.gt(0)].sum()),
                  'returns_value': float(-revenue.loc[revenue.lt(0)].sum())}
    if not all(np.isfinite(value) for value in totals.values()):
        raise ValueError('Nonfinite aggregate revenue; totals exceed supported numeric range')
    return totals


def _identifier(value):
    """Canonicalize numeric cells only; numeric-looking text stays literal."""
    if pd.isna(value):
        return pd.NA
    if isinstance(value, (float, np.floating)) and np.isfinite(value) and float(value).is_integer():
        return str(int(value))
    return str(value).strip()


def _identity_value(value):
    """Typed framing preserves text/number distinctions without int/float drift."""
    if pd.isna(value):
        return ['null', None]
    if isinstance(value, str):
        return ['text', value]
    if isinstance(value, (bool, np.bool_)):
        return ['boolean', bool(value)]
    if isinstance(value, numbers.Integral):
        return ['number', str(int(value))]
    if isinstance(value, numbers.Real):
        number = float(value)
        return ['number', str(int(number)) if np.isfinite(number) and number.is_integer() else repr(number)]
    return [type(value).__name__, str(value)]


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame,pd.DataFrame,dict]:
    """Keep first exact business duplicate; normalize cancellations to -abs(qty).

    Customer-less revenue remains. Invalid price/date/quantity/key rows quarantine.
    Source row records the first occurrence, before deduplication.
    """
    missing = set(COLUMNS)-set(raw.columns)
    if missing:
        raise ValueError(f'Missing required columns: {sorted(missing)}')
    df = raw.rename(columns=COLUMNS).copy()
    df['source_sheet'] = df.get('source_sheet','input')
    df['source_row'] = df.groupby('source_sheet').cumcount()+2
    duplicates = df.duplicated(subset=list(COLUMNS.values()))
    df = df.loc[~duplicates].copy()
    # Identify retained source business lines BEFORE sign/key normalization.
    # JSON framing avoids ambiguous delimiter concatenation in descriptions.
    df['line_id'] = [hashlib.sha256(json.dumps([_identity_value(v) for v in row],
        ensure_ascii=False).encode('utf-8')).hexdigest()
        for row in df[list(COLUMNS.values())].itertuples(index=False, name=None)]
    if not df.line_id.is_unique:
        raise ValueError('Retained source lines have duplicate identities; snapshot not published')
    for col in ['quantity','price']:
        # Float64 BEFORE multiply/abs/negation, including int64 minimum.
        df[col] = pd.to_numeric(df[col],errors='coerce').astype('float64')
    df['invoice_date'] = pd.to_datetime(df.invoice_date,errors='coerce',format='mixed')
    for col in ['invoice', 'product_id', 'customer_id']:
        df[col] = df[col].map(_identifier).astype('string')
    df['country'] = df.country.astype('string').str.strip()
    # Finite inputs can overflow during multiplication or decimal rounding.
    with np.errstate(over='ignore', invalid='ignore'):
        nonfinite_revenue = ~np.isfinite((df.quantity * df.price).round(4))
    invalid = (nonfinite_revenue | df.price.le(0) | df.quantity.eq(0) | ~np.isfinite(df.price) |
               ~np.isfinite(df.quantity) | df.invoice_date.isna() |
               df.invoice.isna() | df.product_id.isna() | df.invoice.eq('') | df.product_id.eq(''))
    # Rejected Excel rows can contain mixed numeric/text metadata too.
    # Give quarantine an explicit serializable schema without dropping nulls.
    for col in ['description', 'customer_id', 'source_sheet']:
        df[col] = df[col].astype('string')
    quarantine = df.loc[invalid].copy()
    quarantine['reason'] = 'invalid price, quantity, timestamp or business key'
    quarantine.loc[nonfinite_revenue.loc[quarantine.index], 'reason'] = 'nonfinite computed revenue'
    df = df.loc[~invalid].copy()
    df['customer_id'] = df.customer_id.replace('',pd.NA).fillna('UNKNOWN')
    df['description'] = df.description.fillna('Unknown description').astype(str)
    df['country'] = df.country.replace('',pd.NA).fillna('Unknown')
    df['is_cancellation'] = df.invoice.str.upper().str.startswith('C')
    positive_cancel = int((df.is_cancellation & df.quantity.gt(0)).sum())
    df['quantity'] = np.where(df.is_cancellation,-df.quantity.abs(),df.quantity)
    df['is_return'] = df.quantity.lt(0)
    df['revenue'] = (df.quantity*df.price).round(4)
    df['date_key'] = df.invoice_date.dt.strftime('%Y%m%d').astype(int)
    df = df.reset_index(drop=True)
    report = {'raw_rows':len(raw),'duplicate_rows':int(duplicates.sum()),
              'quarantined_rows':len(quarantine),'clean_rows':len(df),
              'unknown_customer_rows':int(df.customer_id.eq('UNKNOWN').sum()),
              'cancellation_positive_quantity':positive_cancel,
              **revenue_totals(df.revenue)}
    assert report['raw_rows'] == report['duplicate_rows']+report['quarantined_rows']+report['clean_rows']
    logging.info('Cleaning reconciliation: %s',report)
    return df,quarantine,report


def download(directory: Path) -> tuple[Path,dict]:
    """Stream archive to an atomic file; hash measured local bytes."""
    directory.mkdir(parents=True,exist_ok=True)
    target = directory/'online_retail_ii.zip'
    if not target.exists():
        temporary = target.with_suffix('.part')
        with urllib.request.urlopen(URL,timeout=180) as response,temporary.open('wb') as output:
            while chunk := response.read(1024*1024):
                output.write(chunk)
        temporary.replace(target)
    digest = hashlib.file_digest(target.open('rb'),'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(target.read_bytes()).hexdigest()
    with zipfile.ZipFile(target) as archive:
        names = [n for n in archive.namelist() if n.endswith('.xlsx')]
        if len(names)!=1:
            raise ValueError('Expected exactly one workbook in UCI archive')
        workbook = directory/Path(names[0]).name
        with archive.open(names[0]) as source, workbook.open('wb') as output:
            while chunk := source.read(1024*1024):
                output.write(chunk)
    return workbook,{'source':'UCI Online Retail II','url':URL,'doi':'10.24432/C5CG6D',
                     'license':'CC BY 4.0','sha256':digest,'archive_bytes':target.stat().st_size}


def ingest(path: Path) -> pd.DataFrame:
    if path.suffix.lower()=='.csv':
        return pd.read_csv(path, dtype={'Invoice':'string','StockCode':'string','Customer ID':'string'},
                           keep_default_na=False, na_values=[''])
    if path.suffix.lower() not in {'.xlsx','.xls'}:
        raise ValueError('Input must be CSV or Excel')
    sheets = pd.read_excel(path,sheet_name=None,dtype=object,keep_default_na=False,na_values=[''])
    return pd.concat([frame.assign(source_sheet=name) for name,frame in sheets.items()],ignore_index=True)


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,default=str,allow_nan=False),encoding='utf-8')
