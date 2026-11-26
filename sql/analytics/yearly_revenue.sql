-- RetailPulse: see docs/SQL_GUIDE.md for definitions.
SELECT d.year,sum(f.revenue) AS net_revenue FROM retailpulse.fact_sales f JOIN retailpulse.dim_date d USING(date_key) GROUP BY d.year ORDER BY d.year;
