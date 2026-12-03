-- Fails if any day shows negative revenue (would mean a bad price slipped through)
select *
from {{ ref('daily_revenue') }}
where revenue_usd < 0
