-- RetailPulse: see docs/SQL_GUIDE.md for definitions.
SELECT d.year,d.month,sum(f.revenue) AS net_revenue,sum(CASE WHEN revenue>0 THEN revenue ELSE 0 END) AS gross_revenue FROM retailpulse.fact_sales f JOIN retailpulse.dim_date d USING(date_key) GROUP BY d.year,d.month ORDER BY d.year,d.month;
