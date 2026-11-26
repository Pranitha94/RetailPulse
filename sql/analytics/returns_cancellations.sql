-- RetailPulse: see docs/SQL_GUIDE.md for definitions.
SELECT is_cancellation,is_return,count(*) AS lines,count(DISTINCT invoice) AS documents,sum(revenue) AS net_revenue FROM retailpulse.fact_sales GROUP BY is_cancellation,is_return ORDER BY 1,2;
