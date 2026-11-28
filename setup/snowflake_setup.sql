-- Run once in a Snowsight worksheet (select all, then Ctrl+Shift+Enter).
-- Reuses the AIHA_WH warehouse from the semiconductor project.
use role accountadmin;

create database if not exists net_quality;
create schema if not exists net_quality.raw;      -- loaded by ingestion/
create schema if not exists net_quality.staging;  -- dbt stg_ and int_ models
create schema if not exists net_quality.marts;    -- dbt fct_ / dim_ models

show schemas in database net_quality;
