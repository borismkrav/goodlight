-- Create the view `planner.location_options`.
--
-- One row per `planner.location_option` row: every column of the table, plus
-- the name, borough (`sublocality`), neighborhood, coordinates, and photo of
-- the card's place, read from the `caches.poi` row its `poi_id` points at. The table stores only that id, so
-- a place's details live in one row and a later photo refresh on
-- `caches.poi` shows on every card of that place. The application reads a
-- card as one `LocationOption` with those details, so the stored functions
-- that read, insert, or update a card return it from here.
--
-- `poi_name` is returned as `location_option_name`, the name `LocationOption`
-- and the screen use for a card's place. The join is a left join because an
-- unresolved slot has no place, and its place columns are null.
--
-- This is a repeatable script, so it is edited in place. Its name starts with
-- `0_` so Flyway runs it before the stored functions that return its row
-- type: repeatable scripts run in alphabetical order, and `0` sorts before
-- every letter.

CREATE OR REPLACE VIEW planner.location_options AS
SELECT
    planner.location_option.*,
    caches.poi.poi_name AS location_option_name,
    caches.poi.sublocality,
    caches.poi.neighborhood,
    caches.poi.latitude,
    caches.poi.longitude,
    caches.poi.photo_url
FROM planner.location_option
LEFT JOIN caches.poi
    ON caches.poi.poi_id = planner.location_option.poi_id;
