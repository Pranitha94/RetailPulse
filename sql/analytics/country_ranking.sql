-- RetailPulse: see docs/SQL_GUIDE.md for definitions.
SELECT country,sum(revenue) AS net_revenue,count(DISTINCT invoice) AS documents FROM retailpulse.fact_sales JOIN retailpulse.dim_country USING(country_key) GROUP BY country ORDER BY net_revenue DESC;
