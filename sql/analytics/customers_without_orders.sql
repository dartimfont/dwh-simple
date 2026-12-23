SELECT 
	ac.customer_id,
	atc.city
FROM dwh.anchor_customer ac
LEFT JOIN dwh.tie_order_customer toc
       ON toc.customer_id = ac.customer_id
      AND toc.valid_to IS NULL
LEFT JOIN dwh.attr_customer_city atc
       ON atc.customer_id = ac.customer_id
      AND atc.valid_to IS NULL
WHERE toc.order_id IS NULL;