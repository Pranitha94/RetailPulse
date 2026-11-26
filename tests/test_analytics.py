import pytest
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


def test_cohorts_never_include_future_observation():
    df,_,_ = clean(sample_data())
    c = cohorts(df)
    assert (c.period>=0).all()
    assert (c.active_customers<=c.cohort_size).all()
    assert c.loc[c.period.eq(0),'retention'].eq(1).all()
