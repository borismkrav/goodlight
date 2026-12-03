-- Create the view `planner.shoot_locations`.
--
-- One row per `planner.shoot_location` row: every column of the table, plus
-- the name, borough (`sublocality`), neighborhood, full address
-- (`formatted_address`), coordinates, and photo of the place, read from the
-- `caches.poi` row its `poi_id` points at. The table stores only that id, so the place's
-- details live in one row instead of being copied onto every location that
-- picks it. The application reads a location as one `ShootLocation` with
-- those details, so every view and stored function that returns a location
-- reads it from here.
--
-- `poi_name` is returned as `location_name`, the name `ShootLocation` and the
-- screen use. The join is an inner join because `poi_id` is required on
-- every location.
--
-- This is a repeatable script, so it is edited in place. Its name starts with
-- `0_` so Flyway runs it before the stored functions that return its row
-- type: repeatable scripts run in alphabetical order, and `0` sorts before
-- every letter.

CREATE OR REPLACE VIEW planner.shoot_locations AS
SELECT
    planner.shoot_location.*,
    caches.poi.poi_name AS location_name,
    caches.poi.sublocality,
    caches.poi.neighborhood,
    caches.poi.formatted_address,
    caches.poi.latitude,
    caches.poi.longitude,
    caches.poi.photo_url
FROM planner.shoot_location
JOIN caches.poi
    ON caches.poi.poi_id = planner.shoot_location.poi_id;
