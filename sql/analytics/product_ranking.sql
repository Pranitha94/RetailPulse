-- RetailPulse: see docs/SQL_GUIDE.md for definitions.
SELECT product_id,description,sum(revenue) AS net_revenue,dense_rank() OVER(ORDER BY sum(revenue) DESC) AS revenue_rank FROM retailpulse.fact_sales JOIN retailpulse.dim_product USING(product_key) GROUP BY product_id,description ORDER BY revenue_rank LIMIT 25;
