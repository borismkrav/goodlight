-- Create the `gear` schema and the extension its search uses.
--
-- The `gear` schema holds the shared catalog of mounts, cameras, lenses, and
-- adapters. It is separate from `planner`, which holds what one person owns,
-- so the catalog can be seeded and corrected without touching any person's
-- rows. This script runs before every other `gear` script because they all
-- create objects inside this schema.
--
-- `pg_trgm` is a Postgres extension that scores how similar two strings are
-- by comparing their three-letter pieces. `gear.find_cameras_by_name` and
-- `gear.find_lenses_by_name` use its `similarity` function so "r5" or
-- "Canon EOS R5" still finds the catalog row for the Canon EOS R5.

CREATE SCHEMA IF NOT EXISTS gear;

CREATE EXTENSION IF NOT EXISTS pg_trgm;
