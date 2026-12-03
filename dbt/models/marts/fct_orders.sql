-- Valid orders with the amount converted to USD.
-- FX rates are only published on working days, so we use an ASOF join:
-- each order gets the latest rate on or before its order date.

with orders as (
    select * from {{ ref('stg_orders') }}
    where reject_reason is null
),

fx as (
    select * from {{ ref('stg_fx_rates') }}
)

select
    o.order_id,
    o.customer_id,
    o.product_id,
    o.order_date,
    o.created_at,
    o.status,
    o.quantity,
    o.unit_price,
    o.currency,
    o.quantity * o.unit_price                                  as amount_local,
    fx.rate_date                                               as fx_rate_date,
    fx.usd_rate,
    round(o.quantity * o.unit_price / fx.usd_rate, 2)          as amount_usd
from orders o
asof left join fx
    on o.currency = fx.currency
   and o.order_date >= fx.rate_date
