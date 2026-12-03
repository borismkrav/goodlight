-- Drop `planner.person_google_places`: the app no longer searches with Google Places.
--
-- Location search uses only Nominatim and Photon now, so no person has a
-- Google key or usage access to store. The stored functions that return this
-- table's row type are dropped first, because Postgres refuses to drop a table
-- whose row type a function still uses, and this script runs before the
-- repeatable scripts that used to recreate them.

DROP FUNCTION IF EXISTS planner.get_person_google_places(uuid);
DROP FUNCTION IF EXISTS planner.record_person_google_places_test(uuid, boolean, text, integer);
DROP FUNCTION IF EXISTS planner.set_person_google_places_api_key(uuid, bytea, text);
DROP FUNCTION IF EXISTS planner.set_person_google_places_enabled(uuid, boolean);
DROP FUNCTION IF EXISTS planner.set_person_google_places_usage_access(uuid, bytea, text, text, text);

DROP TABLE IF EXISTS planner.person_google_places;
