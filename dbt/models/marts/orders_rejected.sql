-- Rows we could not use, and why. Someone can review these each morning.
select
    order_id,
    customer_id,
    product_id,
    quantity,
    unit_price,
    currency,
    created_at,
    reject_reason,
    _source_file
from {{ ref('stg_orders') }}
where reject_reason is not null
