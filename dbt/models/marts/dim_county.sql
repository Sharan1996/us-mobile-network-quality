-- One row per US county: names, population, land area and a simple density class.

with counties as (

    select * from {{ ref('stg_census_counties') }}

),

population as (

    select * from {{ ref('stg_census_county_population') }}

)

select
    c.county_fips,
    c.county_name,
    c.state_abbr,
    c.state_name,
    c.county_name || ', ' || c.state_abbr                         as county_label,
    p.population,
    p.population_year,
    c.land_area_km2 / 2.58999                                     as land_area_sqmi,
    p.population / nullif(c.land_area_km2 / 2.58999, 0)           as people_per_sqmi,
    case
        when p.population is null                                 then 'Unknown'
        when p.population / nullif(c.land_area_km2 / 2.58999, 0) >= 1000 then 'Urban'
        when p.population / nullif(c.land_area_km2 / 2.58999, 0) >= 250  then 'Suburban'
        when p.population / nullif(c.land_area_km2 / 2.58999, 0) >= 50   then 'Small town'
        else 'Rural'
    end                                                           as density_class,
    c.centroid_lon,
    c.centroid_lat
from counties c
left join population p on c.county_fips = p.county_fips
