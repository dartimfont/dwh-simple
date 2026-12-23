SELECT 
	oc.customer_id,
	oc.order_id,
	oa.amount,
	SUM(oa.amount) OVER (
		PARTITION BY oc.customer_id
		ORDER BY oc.order_id
		ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
	)
FROM dwh.tie_order_customer oc
JOIN dwh.attr_order_amount oa
  ON oa.order_id = oc.order_id 
 AND oa.valid_to IS NULL
WHERE oc.valid_to IS NULL
ORDER BY oc.customer_id, oc.order_id;