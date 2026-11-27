"""Reproducible CLI; local detailed data is never a publication artifact."""
from __future__ import annotations

import argparse
import logging
import os
import time
from pathlib import Path

from dotenv import load_dotenv

from retailpulse.analytics import cluster_customers,cohorts,kpis,rfm
from retailpulse.etl import clean,download,ingest,sample_data,write_json
from retailpulse.forecast import forecast_revenue
from retailpulse.warehouse import export_star,load_postgres,star_schema
from retailpulse.snapshots import HASHED_FILES, artifact_hash, staged_snapshot


def run_pipeline(mode: str,output: Path,reports: Path,input_path: Path | None = None,
                 database_url: str | None = None) -> dict:
    output, reports = Path(output).absolute(), Path(reports).absolute()
    with staged_snapshot(output, reports) as (stage_output, stage_reports):
        metrics = _build_snapshot(mode, stage_output, stage_reports, input_path, database_url)
        write_json(stage_output/'manifest.json', {
            'version': 2, 'mode': metrics['mode'], 'reports': str(reports.resolve()),
            'metrics': metrics, 'artifacts': {
                name: artifact_hash(stage_output/name) for name in HASHED_FILES
                if (stage_output/name).is_file()}})
    return metrics


def _build_snapshot(mode: str,output: Path,reports: Path,input_path: Path | None = None,
                    database_url: str | None = None) -> dict:
    started = time.perf_counter()
    output.mkdir(parents=True,exist_ok=True)
    reports.mkdir(parents=True,exist_ok=True)
    label = {'sample':'SYNTHETIC SAMPLE','uci':'FULL UCI ONLINE RETAIL II','file':'USER PROVIDED FILE'}[mode]
    provenance = {'source':label,'seed':42} if mode=='sample' else {'source':label}
    if mode=='sample':
        raw = sample_data()
    else:
        if mode=='uci':
            input_path,provenance = download(Path('data/raw'))
        if input_path is None:
            raise ValueError('file mode requires input_path')
        raw = ingest(input_path)
    transactions,quarantine,quality = clean(raw)
    if transactions.empty:
        raise ValueError('No valid transactions after cleaning')
    transactions.to_parquet(output/'transactions.parquet',index=False)
    quarantine.to_parquet(output/'quarantine.parquet',index=False)
    customers,clustering = cluster_customers(rfm(transactions))
    customers.to_parquet(output/'customers.parquet',index=False)
    cohorts(transactions).to_csv(output/'cohorts.csv',index=False)
    try:
        daily,backtest,future,forecast = forecast_revenue(transactions)
        daily.rename_axis('date').to_csv(output/'daily.csv')
        backtest.to_csv(output/'backtest.csv',index=False)
        future.to_csv(output/'future.csv',index=False)
    except ValueError as error:
        forecast = {'unavailable':str(error),'scope':'global'}
        for name in ['daily.csv','backtest.csv','future.csv']:
            (output/name).unlink(missing_ok=True)
    tables = star_schema(transactions)
    export_star(tables,output/'powerbi')

    countries = transactions.groupby('country').revenue.sum().sort_values(ascending=False)
    products = transactions.groupby('product_id').revenue.sum().sort_values(ascending=False)
    metrics = {'mode':label,'provenance':provenance,'quality':quality,'kpis':kpis(transactions),
               'clustering':clustering,'forecast':forecast,
               'date_min':str(transactions.invoice_date.min()),'date_max':str(transactions.invoice_date.max()),
               'countries':len(countries),'products':len(products),'rfm_customers':len(customers),
               'top_countries':countries.head(10).to_dict(),'top_products':products.head(10).to_dict(),
               'warehouse_loaded':bool(database_url),'elapsed_seconds':round(time.perf_counter()-started,3)}
    write_json(reports/'metrics.json',metrics)
    write_json(reports/'provenance.json',provenance)
    write_json(output/'manifest.json',{'mode':label,'reports':str(reports.resolve()),'metrics':metrics})
    v = metrics['kpis']
    insights = f'''# Measured business insights — {label}

Source window: {metrics['date_min']} to {metrics['date_max']}. GBP; no currency conversion.

- Net revenue: £{v['net_revenue']:,.2f}; positive-line gross: £{v['gross_revenue']:,.2f}; returns magnitude: £{v['returns_value']:,.2f}.
- {v['positive_orders']:,} positive purchase invoices; positive-order AOV £{v['positive_order_aov']:,.2f}.
- {v['customers']:,} known transacting customers; repeat purchase rate {v['repeat_purchase_rate']:.1%} among known purchasers.
- Largest net-revenue country: {countries.index[0]} (£{countries.iloc[0]:,.2f}); concentration is exposure, not proof of opportunity elsewhere.
- {quality['unknown_customer_rows']:,} lines lack a customer ID; retain their revenue, exclude them from RFM/cohorts.
- {quality['duplicate_rows']:,} exact business duplicates removed; {quality['quarantined_rows']:,} invalid lines quarantined. Duplicates may be genuine repeated scans: sensitivity to this policy is a limitation.
- Investigate high-return products and country concentration before commercial action. No cost, profit, inventory, causal uplift or churn labels are available.

Clustering comparison (log-transformed standardized positive-purchase RFM): {clustering}.
Forecast selection: {forecast.get('selected_model','unavailable')}; selection uses validation MAE only. See metrics.json for final heldout errors, not training fit.
Partial first/last calendar periods and missing trading dates affect trend comparisons.
'''
    (reports/'BUSINESS_INSIGHTS.md').write_text(insights,encoding='utf-8')
    if database_url:
        load_postgres(tables,database_url)
    logging.info('Completed %s: %s cleaned lines',label,len(transactions))
    return metrics


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(description='RetailPulse reproducible analytics')
    sub = parser.add_subparsers(dest='command',required=True)
    run = sub.add_parser('run',help='clean, analyze, forecast and export a full snapshot')
    run.add_argument('--mode',choices=['sample','uci','file'],default='sample')
    run.add_argument('--input',type=Path)
    run.add_argument('--output',type=Path,default=Path('data/processed/sample'))
    run.add_argument('--reports',type=Path,default=Path('reports/sample'))
    run.add_argument('--postgres',action='store_true',help='load RETAILPULSE_DATABASE_URL from environment')
    args = parser.parse_args(argv)
    if args.mode=='file' and args.input is None:
        parser.error('file mode requires --input')
    url = os.getenv('RETAILPULSE_DATABASE_URL') if args.postgres else None
    if args.postgres and not url:
        parser.error('--postgres requires RETAILPULSE_DATABASE_URL')
    logging.basicConfig(level=logging.INFO,format='%(levelname)s %(message)s')
    result = run_pipeline(args.mode,args.output,args.reports,args.input,url)
    print(f"{result['mode']}: {result['quality']['clean_rows']:,} cleaned lines; net GBP {result['kpis']['net_revenue']:,.2f}; reports={args.reports}")
    return 0


if __name__=='__main__':
    raise SystemExit(main())
