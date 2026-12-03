-- Drop `planner.google_places_monthly_usage`: the app no longer searches with Google Places.
--
-- No Google call is made, so there is nothing to count. The stored functions
-- that return this table's row type are dropped first, because Postgres
-- refuses to drop a table whose row type a function still uses.

DROP FUNCTION IF EXISTS planner.get_google_places_monthly_usage(uuid, date);
DROP FUNCTION IF EXISTS planner.reserve_google_places_call(uuid, date, integer);

DROP TABLE IF EXISTS planner.google_places_monthly_usage;
