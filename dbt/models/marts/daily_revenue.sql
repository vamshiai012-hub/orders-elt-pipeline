-- Daily sales summary for the reporting dashboard (Power BI reads this table).
select
    order_date,
    count(*)                                                    as orders,
    count(distinct customer_id)                                 as customers,
    sum(quantity)                                               as units,
    round(sum(amount_usd) filter (where status in ('completed', 'shipped')), 2) as revenue_usd,
    round(sum(amount_usd) filter (where status = 'refunded'), 2)               as refunded_usd,
    count(*) filter (where status = 'cancelled')                as cancelled_orders
from {{ ref('fct_orders') }}
group by order_date
order by order_date
