{{ config(severity = 'warn') }}

-- Warns if a quarter covers fewer than 2,800 of the ~3,200 US counties:
-- a sign the US filter or the spatial join dropped data.

select quarter_start, count(*) as counties_with_data
from {{ ref('fct_county_network_quality') }}
group by quarter_start
having count(*) < 2800
