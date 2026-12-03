-- Create the `planner` schema.
--
-- A Postgres schema is a named group of tables and functions inside one
-- database. Every planning object lives in `planner` so it stays separate
-- from `public`, the default schema, where Flyway keeps
-- `flyway_schema_history`. This script runs first because every later
-- `planner` script creates objects inside this schema.

CREATE SCHEMA IF NOT EXISTS planner;
