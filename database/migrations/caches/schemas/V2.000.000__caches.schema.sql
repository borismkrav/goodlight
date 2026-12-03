-- Create the `caches` schema.
--
-- Resolved cities and landmarks live here, separate from `planner`, so a
-- plan can point at a place without storing the geocoder
-- response on the plan row. Flyway keeps its history table in `public`.

CREATE SCHEMA IF NOT EXISTS caches;
