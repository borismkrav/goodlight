-- Constraints for `caches.poi`.
--
-- The versioned script creates the columns only. The primary key, the
-- checks, and the unique index live here. The foreign key to
-- `caches.locality` is in `R__caches.locality.sql`, next to `pk_locality`.
-- `fk_shoot_schedule_poi`, `fk_shoot_location_poi`, and
-- `fk_location_option_poi` are here because dropping `pk_poi` removes them.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE planner.location_option DROP CONSTRAINT IF EXISTS fk_location_option_poi;
ALTER TABLE planner.shoot_location DROP CONSTRAINT IF EXISTS fk_shoot_location_poi;
ALTER TABLE planner.shoot_schedule DROP CONSTRAINT IF EXISTS fk_shoot_schedule_poi;
ALTER TABLE caches.poi DROP CONSTRAINT IF EXISTS ck_poi_viewport_complete;
ALTER TABLE caches.poi DROP CONSTRAINT IF EXISTS ck_poi_provider;
ALTER TABLE caches.poi DROP CONSTRAINT IF EXISTS pk_poi;
DROP INDEX IF EXISTS caches.ux_poi_name_locality;

ALTER TABLE caches.poi
    ADD CONSTRAINT pk_poi PRIMARY KEY (poi_id);

-- The geocoders this application can call. A new geocoder adds its name here.
ALTER TABLE caches.poi
    ADD CONSTRAINT ck_poi_provider
        CHECK (provider IN ('nominatim', 'photon'));

-- A viewport is a rectangle, so it is stored with all four corners or not at
-- all. Three corners would not describe an area a search could use.
ALTER TABLE caches.poi
    ADD CONSTRAINT ck_poi_viewport_complete
        CHECK (
            num_nulls(
                viewport_low_latitude,
                viewport_low_longitude,
                viewport_high_latitude,
                viewport_high_longitude
            ) IN (0, 4)
        );

CREATE UNIQUE INDEX ux_poi_name_locality
    ON caches.poi (lower(poi_name), locality_id);

ALTER TABLE planner.shoot_schedule
    ADD CONSTRAINT fk_shoot_schedule_poi
        FOREIGN KEY (poi_id) REFERENCES caches.poi (poi_id);

ALTER TABLE planner.shoot_location
    ADD CONSTRAINT fk_shoot_location_poi
        FOREIGN KEY (poi_id) REFERENCES caches.poi (poi_id);

ALTER TABLE planner.location_option
    ADD CONSTRAINT fk_location_option_poi
        FOREIGN KEY (poi_id) REFERENCES caches.poi (poi_id);

COMMENT ON TABLE caches.poi IS 'One row per resolved landmark, pointing at its locality.';
