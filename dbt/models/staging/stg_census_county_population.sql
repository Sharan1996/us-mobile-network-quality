select
    county_fips,
    population,
    population_year
from {{ source('raw', 'census_county_population') }}
