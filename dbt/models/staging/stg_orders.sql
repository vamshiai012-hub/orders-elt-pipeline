-- Clean up the raw order rows: fix types, tidy text, drop exact duplicates.
-- Bad rows are NOT removed here. They get flagged so we can report on them.

with source as (
    select * from {{ source('raw', 'orders') }}
),

typed as (
    select
        trim(order_id)                          as order_id,
        nullif(trim(customer_id), '')           as customer_id,
        trim(product_id)                        as product_id,
        try_cast(quantity as integer)           as quantity,
        try_cast(unit_price as decimal(10, 2))  as unit_price,
        upper(trim(currency))                   as currency,
        lower(trim(status))                     as status,
        try_cast(created_at as timestamp)       as created_at,
        _source_file,
        _loaded_at
    from source
),

deduped as (
    -- the same order can show up twice in an export; keep one copy
    select *
    from typed
    qualify row_number() over (partition by order_id order by _loaded_at) = 1
)

select
    *,
    cast(created_at as date) as order_date,
    case
        when customer_id is null then 'missing customer_id'
        when unit_price is null or unit_price <= 0 then 'invalid unit_price'
        when quantity is null or quantity <= 0 then 'invalid quantity'
        when created_at is null then 'invalid created_at'
        else null
    end as reject_reason
from deduped
