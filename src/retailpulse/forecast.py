"""Chronological validation selection, untouched final holdout, genuine future."""
from __future__ import annotations

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing


def error_metrics(actual: np.ndarray, predicted: np.ndarray) -> dict:
    actual,predicted = np.asarray(actual,dtype=float),np.asarray(predicted,dtype=float)
    if (actual.ndim != 1 or predicted.ndim != 1 or actual.shape != predicted.shape
            or not actual.size or not np.isfinite(actual).all() or not np.isfinite(predicted).all()):
        raise ValueError('Metrics require equal nonempty finite one-dimensional arrays')
    with np.errstate(over='ignore', invalid='ignore'):
        errors = actual - predicted
    if not np.isfinite(errors).all():
        raise ValueError('Metric errors exceed supported numeric range')
    scale = max(float(np.abs(errors).max()), 1.0)
    normalized = errors / scale
    ratio_scale = max(scale, float(np.abs(actual).max()))
    denominator = np.abs(actual / ratio_scale).sum()
    with np.errstate(over='ignore', invalid='ignore'):
        scores = {'mae': float(np.abs(normalized).mean() * scale),
                  'rmse': float(np.sqrt(np.mean(normalized**2)) * scale),
                  'wape': float(np.abs(errors / ratio_scale).sum() / denominator) if denominator else None}
    if any(value is not None and not np.isfinite(value) for value in scores.values()):
        raise ValueError('Metric results exceed supported numeric range')
    return scores


def _predict(train: pd.Series, steps: int, name: str) -> np.ndarray:
    if name=='seasonal_naive':
        return np.resize(train.iloc[-7:].to_numpy(),steps)

    # Fit in scaled units for numerical stability with high-magnitude UCI revenue.
    scale = max(float(train.abs().mean()),1.)
    model = ExponentialSmoothing(train/scale,trend='add',damped_trend=True,
              seasonal='add',seasonal_periods=7,initialization_method='estimated')
    fit = model.fit(optimized=True,use_brute=False)
    return np.asarray(fit.forecast(steps))*scale


def forecast_revenue(df: pd.DataFrame, horizon: int = 30, holdout: int = 28) -> tuple[pd.Series,pd.DataFrame,pd.DataFrame,dict]:
    """Daily net; fill nontrading days zero. Final source day may be partial.

    Two fixed 28-day blocks follow training. Winner uses validation MAE only.
    Both models refit on train+validation for test; winner refits all for future.
    No confidence interval is claimed or fabricated.
    """
    if horizon<1 or holdout<7:
        raise ValueError('horizon must be positive and holdout >=7')
    daily = df.groupby(df.invoice_date.dt.normalize()).revenue.sum().sort_index().asfreq('D',fill_value=0.)
    daily.name = 'net_revenue'
    if len(daily)<max(84,2*holdout+28):
        raise ValueError('At least 84 daily observations and 28 training days required')
    train,validation,test = daily.iloc[:-2*holdout],daily.iloc[-2*holdout:-holdout],daily.iloc[-holdout:]
    validation_metrics,test_metrics = {},{}
    predictions = pd.DataFrame({'date':test.index,'actual':test.values})
    for name in ['seasonal_naive','holt_winters']:
        validation_metrics[name] = error_metrics(validation.to_numpy(),_predict(train,len(validation),name))
        prediction = _predict(daily.iloc[:-holdout],len(test),name)
        test_metrics[name] = error_metrics(test.to_numpy(),prediction)
        predictions[name] = prediction
    winner = min(validation_metrics,key=lambda name:validation_metrics[name]['mae'])
    future = pd.DataFrame({'date':pd.date_range(daily.index.max()+pd.Timedelta(days=1),periods=horizon),
                           'forecast':_predict(daily,horizon,winner)})
    report = {'selected_model':winner,'selection_rule':'lowest validation MAE (test never used)',
              'train_start':str(train.index.min().date()),'train_end':str(train.index.max().date()),
              'validation_start':str(validation.index.min().date()),'validation_end':str(validation.index.max().date()),
              'test_start':str(test.index.min().date()),'test_end':str(test.index.max().date()),
              'future_start':str(future.date.min().date()),'future_end':str(future.date.max().date()),
              'validation_metrics':validation_metrics,'test_metrics':test_metrics,
              'daily_observations':len(daily),'frequency':'calendar day; absent days zero',
              'scope':'global all countries, all cleaned transactions',
              'caveat':'Boundary dates may be partial. Forecast dates follow historical dataset, not today. No prediction interval.'}
    return daily,predictions,future,report
