import json

import numpy as np
import pytest
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
import pandas as pd
from retailpulse.etl import clean,sample_data
from retailpulse.analytics import kpis,rfm,cluster_customers,cohorts


def test_kpis_reconcile_and_unknown_excluded_from_customers():
    df,_,_ = clean(sample_data())
    values = kpis(df)
    assert abs(values['net_revenue']-(values['gross_revenue']-values['returns_value'])) < .001
    assert values['customers'] == df.loc[df.customer_id.ne('UNKNOWN'),'customer_id'].nunique()
    assert kpis(df.iloc[:0])['positive_order_aov'] == 0


@pytest.mark.parametrize('revenues', [[1e308, 1e308], [-1e308, -1e308], [1e308, 1e308, -1e308, -1e308], [float('nan')], [float('inf')]])
def test_kpis_reject_nonfinite_revenue_before_reporting(revenues):
    frame = pd.DataFrame({'invoice': [str(i) for i in range(len(revenues))],
                          'customer_id': 'A', 'revenue': revenues})
    with pytest.raises(ValueError, match='Nonfinite (aggregate|line) revenue'):
        kpis(frame)


def test_rfm_has_positive_acquisition_and_reproducible_clusters():
    df,_,_ = clean(sample_data())
    r = rfm(df)
    assert 'UNKNOWN' not in r.customer_id.values
    assert r.recency.min() >= 1
    assert r.frequency.min() >= 1
    a,m = cluster_customers(r)
    b,n = cluster_customers(r)
    pd.testing.assert_frame_equal(a,b)
    assert set(m) == {'kmeans','agglomerative'}
    assert all(-1 <= v['silhouette'] <= 1 for v in m.values())
    assert m == n
    small, metrics = cluster_customers(r.iloc[:2])
    assert not metrics
    assert len(small)==2


@pytest.mark.parametrize(('late_customer', 'late_revenue'), [('A', -10), ('UNKNOWN', 10), ('UNKNOWN', -10)])
def test_cohort_observation_includes_return_and_unknown_activity(late_customer, late_revenue):
    frame = pd.DataFrame({'customer_id': ['A', late_customer], 'revenue': [10, late_revenue],
        'invoice_date': pd.to_datetime(['2011-01-01', '2011-03-01'])})
    result = cohorts(frame)
    assert result.cohort.tolist() == ['2011-01'] * 3
    assert result.period.tolist() == [0, 1, 2]
    assert result.retention.tolist() == [1, 0, 0]
    assert cohorts(frame.iloc[:1]).period.tolist() == [0]
    assert cohorts(frame.iloc[:0]).empty


@pytest.mark.parametrize(('size', 'rare_index'), [(2100, 14), (10001, 10000)])
def test_rare_cluster_keeps_labels_when_uniform_silhouette_is_unavailable(size, rare_index):
    customers = pd.DataFrame(np.ones((size, 3)), columns=['recency', 'frequency', 'monetary'])
    customers.loc[rare_index, 'monetary'] = 1000
    result, metrics = cluster_customers(customers)
    assert len(result) == size
    for name, metric in metrics.items():
        assert result[name].nunique() == 2
        assert metric['silhouette'] is None
        assert metric['silhouette_unavailable_reason'] == 'uniform sample has 1 label; requires 2 to sample_size - 1'
        assert metric['silhouette_sample_size'] == 2000
        assert metric['clusters'] == 2
    json.dumps(metrics, allow_nan=False)


def test_valid_silhouette_matches_existing_uniform_sample_exactly():
    rng = np.random.RandomState(123)
    customers = pd.DataFrame(rng.uniform(1, 100, (2100, 3)), columns=['recency', 'frequency', 'monetary'])
    result, metrics = cluster_customers(customers)
    features = StandardScaler().fit_transform(np.log1p(customers))
    for name, metric in metrics.items():
        with threadpool_limits(limits=1):
            expected = silhouette_score(features, result[name], sample_size=2000, random_state=42)
        assert metric['silhouette'] == pytest.approx(expected, abs=1e-14, rel=0)
        assert 'silhouette_unavailable_reason' not in metric
    json.dumps(metrics, allow_nan=False)


def test_cohorts_never_include_future_observation():
    df,_,_ = clean(sample_data())
    c = cohorts(df)
    assert (c.period>=0).all()
    assert (c.active_customers<=c.cohort_size).all()
    assert c.loc[c.period.eq(0),'retention'].eq(1).all()
