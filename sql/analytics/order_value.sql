-- RetailPulse: see docs/SQL_GUIDE.md for definitions.
SELECT sum(revenue)/NULLIF(count(DISTINCT invoice),0) AS net_per_document, sum(revenue) FILTER(WHERE revenue>0)/NULLIF(count(DISTINCT invoice) FILTER(WHERE revenue>0),0) AS positive_order_aov FROM retailpulse.fact_sales;
