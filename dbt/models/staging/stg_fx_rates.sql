select
    rate_date,
    upper(currency) as currency,
    usd_rate
from {{ source('raw', 'fx_rates') }}

union all

-- USD -> USD is always 1, so USD orders join like everything else
select distinct rate_date, 'USD', 1.0
from {{ source('raw', 'fx_rates') }}
