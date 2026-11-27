"""Financial definitions and customer analytics (no invented margin or costs)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from retailpulse.etl import revenue_totals


def kpis(df: pd.DataFrame) -> dict:
    positive = df.loc[df.revenue.gt(0)]
    known = positive.loc[positive.customer_id.ne('UNKNOWN')]
    frequencies = known.groupby('customer_id').invoice.nunique()
    orders = df.invoice.nunique()
    positive_orders = positive.invoice.nunique()
    totals = revenue_totals(df.revenue)
    net, gross = totals['net_revenue'], totals['gross_revenue']
    return {**totals,
            'orders':int(orders),'positive_orders':int(positive_orders),
            'customers':int(df.loc[df.customer_id.ne('UNKNOWN'),'customer_id'].nunique()),
            'purchasing_customers':len(frequencies),
            'repeat_purchase_rate':float(frequencies.gt(1).mean()) if len(frequencies) else 0.,
            'positive_order_aov':gross/positive_orders if positive_orders else 0.,
            'net_per_document':net/orders if orders else 0.}


def rfm(df: pd.DataFrame, as_of: pd.Timestamp | None = None) -> pd.DataFrame:
    """Positive purchases only: monetary is gross purchase spend, not net CLV."""
    purchase = df.loc[df.revenue.gt(0)&df.customer_id.ne('UNKNOWN')]
    columns = ['customer_id','recency','frequency','monetary','segment']
    if purchase.empty:
        return pd.DataFrame(columns=columns)
    as_of = pd.Timestamp(as_of) if as_of is not None else df.invoice_date.max().normalize()+pd.Timedelta(days=1)
    purchase = purchase.loc[purchase.invoice_date.lt(as_of)]
    grouped = purchase.groupby('customer_id').agg(last_purchase=('invoice_date','max'),
                 frequency=('invoice','nunique'),monetary=('revenue','sum')).reset_index()
    grouped['recency'] = (as_of-grouped.pop('last_purchase')).dt.days.clip(lower=1)
    grouped['segment'] = np.select(
        [grouped.recency.le(30)&grouped.frequency.ge(5),grouped.recency.gt(90),grouped.frequency.eq(1)],
        ['Champions','At risk','New / one-time'],default='Active')
    return grouped[columns]


def cluster_customers(customers: pd.DataFrame, seed: int = 42) -> tuple[pd.DataFrame,dict]:
    """Both algorithms fit all customers; silhouette evaluated on <=2,000 rows."""
    result = customers.copy()
    if len(result)<6:
        result['kmeans'] = -1
        result['agglomerative'] = -1
        return result,{}
    features = StandardScaler().fit_transform(np.log1p(result[['recency','frequency','monetary']]))
    n = min(4,len(result)-1,len(np.unique(features,axis=0)))
    if n<2:
        result['kmeans'] = -1
        result['agglomerative'] = -1
        return result,{}
    metrics = {}
    with threadpool_limits(limits=1):
        for name,model in [('kmeans',KMeans(n_clusters=n,n_init=10,random_state=seed)),
                           ('agglomerative',AgglomerativeClustering(n_clusters=n))]:
            labels = model.fit_predict(features)
            result[name] = labels
            sample_size = min(2000, len(features))
            indices = np.random.RandomState(seed).permutation(len(features))[:sample_size]
            label_count = len(np.unique(labels[indices]))
            metric = {'silhouette': None, 'clusters': n, 'customers': len(features),
                      'silhouette_sample_size': sample_size}
            if 2 <= label_count < sample_size:
                metric['silhouette'] = float(silhouette_score(
                    features, labels, sample_size=sample_size, random_state=seed))
            else:
                metric['silhouette_unavailable_reason'] = (
                    f'uniform sample has {label_count} label; requires 2 to sample_size - 1')
            metrics[name] = metric
    return result,metrics


def cohorts(df: pd.DataFrame) -> pd.DataFrame:
    positive = df.loc[df.revenue.gt(0)&df.customer_id.ne('UNKNOWN')].copy()
    if positive.empty:
        return pd.DataFrame(columns=['cohort','period','active_customers','cohort_size','retention'])
    positive['month'] = positive.invoice_date.dt.to_period('M')
    positive['cohort'] = positive.groupby('customer_id').month.transform('min')
    positive['period'] = positive.month.astype('int64')-positive.cohort.astype('int64')
    active = positive.groupby(['cohort','period']).customer_id.nunique()
    sizes = positive.groupby('cohort').customer_id.nunique()
    last = df.invoice_date.max().to_period('M').ordinal
    grid = [(c,p) for c in sizes.index for p in range(last-c.ordinal+1)]
    output = active.reindex(pd.MultiIndex.from_tuples(grid,names=['cohort','period']),fill_value=0).rename('active_customers').reset_index()
    output['cohort_size'] = output.cohort.map(sizes)
    output['retention'] = output.active_customers/output.cohort_size
    output['cohort'] = output.cohort.astype(str)
    return output
