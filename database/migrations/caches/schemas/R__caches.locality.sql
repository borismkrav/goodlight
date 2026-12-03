-- Constraints for `caches.locality`.
--
-- The versioned script creates the columns only. The primary key, the
-- unique index, the checks, and the foreign keys that reference this table
-- live here. Dropping `pk_locality` also drops those foreign keys, so they are
-- recreated in this file. `fk_poi_locality` and
-- `fk_shoot_schedule_locality` would disappear if they lived in another
-- repeatable file that Flyway did not re-run.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE planner.shoot_schedule DROP CONSTRAINT IF EXISTS fk_shoot_schedule_locality;
ALTER TABLE caches.poi DROP CONSTRAINT IF EXISTS fk_poi_locality;
ALTER TABLE caches.locality DROP CONSTRAINT IF EXISTS ck_locality_viewport_complete;
ALTER TABLE caches.locality DROP CONSTRAINT IF EXISTS ck_locality_provider;
ALTER TABLE caches.locality DROP CONSTRAINT IF EXISTS pk_locality;
DROP INDEX IF EXISTS caches.ux_locality_identity;

ALTER TABLE caches.locality
    ADD CONSTRAINT pk_locality PRIMARY KEY (locality_id);

-- The geocoders this application can call. A new geocoder adds its name here.
ALTER TABLE caches.locality
    ADD CONSTRAINT ck_locality_provider
        CHECK (provider IN ('nominatim', 'photon'));

-- A viewport is a rectangle, so it is stored with all four corners or not at
-- all. Three corners would not describe an area a search could use.
ALTER TABLE caches.locality
    ADD CONSTRAINT ck_locality_viewport_complete
        CHECK (
            num_nulls(
                viewport_low_latitude,
                viewport_low_longitude,
                viewport_high_latitude,
                viewport_high_longitude
            ) IN (0, 4)
        );

-- One row per locality name, state, and country. A null state matches another
-- null state because both become an empty string in the index.
CREATE UNIQUE INDEX ux_locality_identity
    ON caches.locality (
        lower(locality),
        lower(country_code),
        lower(coalesce(administrative_area_level_1, ''))
    );

ALTER TABLE caches.poi
    ADD CONSTRAINT fk_poi_locality
        FOREIGN KEY (locality_id) REFERENCES caches.locality (locality_id);

ALTER TABLE planner.shoot_schedule
    ADD CONSTRAINT fk_shoot_schedule_locality
        FOREIGN KEY (locality_id) REFERENCES caches.locality (locality_id);

COMMENT ON TABLE caches.locality IS 'One row per resolved locality (city or town), including its timezone.';
