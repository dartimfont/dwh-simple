SELECT 
	ks.status_name,
	COUNT(*) AS order_cnt,
	RANK() OVER (ORDER BY COUNT(*) DESC) AS rnk
FROM dwh.anchor_order ao
JOIN dwh.attr_order_status aos
  ON ao.order_id = aos.order_id 
 AND aos.valid_to IS NULL
JOIN dwh.knot_status ks
  ON ks.status_id = aos.status_id
GROUP BY ks.status_name;