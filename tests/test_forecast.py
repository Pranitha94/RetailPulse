import numpy as np
import pandas as pd
import pytest
from retailpulse.forecast import forecast_revenue,error_metrics
from retailpulse.etl import clean,sample_data


def test_forecast_chronological_holdout_and_future_separate():
    df,_,_ = clean(sample_data())
    daily,backtest,future,report = forecast_revenue(df,horizon=14,holdout=28)
    assert len(future)==14
    assert pd.Timestamp(future.date.min()) > daily.index.max()
    assert pd.Timestamp(report['train_end']) < pd.Timestamp(report['validation_start'])
    assert pd.Timestamp(report['validation_end']) < pd.Timestamp(report['test_start'])
    assert len(backtest)==28
    assert set(report['test_metrics']) == {'seasonal_naive','holt_winters'}
    expected = min(report['validation_metrics'],key=lambda x:report['validation_metrics'][x]['mae'])
    assert report['selected_model']==expected
    changed = df.copy()
    changed.loc[changed.invoice_date.ge(pd.Timestamp(report['test_start'])),'revenue'] *= 100
    *_,other = forecast_revenue(changed,horizon=14,holdout=28)
    assert report['validation_metrics']==other['validation_metrics']
    assert report['selected_model']==other['selected_model']


def test_safe_errors_and_insufficient_data():
    assert error_metrics(np.zeros(3),np.zeros(3))['wape'] is None
    with pytest.raises(ValueError,match='84'):
        forecast_revenue(pd.DataFrame({'invoice_date':pd.date_range('2020-01-01',periods=10),'revenue':np.ones(10)}))
    with pytest.raises(ValueError,match='positive'):
        forecast_revenue(pd.DataFrame(),horizon=0)
