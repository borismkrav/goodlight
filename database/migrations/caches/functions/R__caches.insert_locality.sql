-- `caches.insert_locality`: write one locality and return the row.
--
-- `PlaceResolutionService._insert_locality` calls this through
-- `DbService.call_sp_one`. The application supplies the id and the timezone.
-- A second insert of the same locality name, state, and country fails the
-- unique index; the application looks up that row before inserting.
-- `retrieved_at` is set here to the time of the insert, which is when the
-- geocoder answered, so the application cannot store a time that disagrees.
--
-- Argument names start with `_` so each value in `VALUES` names the column
-- it fills. A bare name such as `locality` would be the column, not the
-- argument.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. To
-- change the function, edit this file; do not add a new versioned script.
--
-- The DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list.

DROP FUNCTION IF EXISTS caches.insert_locality(
    text, text, text, text, text, text, text,
    double precision, double precision,
    double precision, double precision, double precision, double precision,
    text[], text, text, text
);

CREATE FUNCTION caches.insert_locality(
    _locality_id                 text,
    _locality                    text,
    _administrative_area_level_2 text,
    _administrative_area_level_1 text,
    _country                     text,
    _country_code                text,
    _formatted_address           text,
    _latitude                    double precision,
    _longitude                   double precision,
    _viewport_low_latitude       double precision,
    _viewport_low_longitude      double precision,
    _viewport_high_latitude      double precision,
    _viewport_high_longitude     double precision,
    _place_types                 text[],
    _provider                    text,
    _provider_place_id           text,
    _timezone_name               text
)
RETURNS SETOF caches.locality
LANGUAGE sql
AS $$
    INSERT INTO caches.locality (
        locality_id,
        locality,
        administrative_area_level_2,
        administrative_area_level_1,
        country,
        country_code,
        formatted_address,
        latitude,
        longitude,
        viewport_low_latitude,
        viewport_low_longitude,
        viewport_high_latitude,
        viewport_high_longitude,
        place_types,
        provider,
        provider_place_id,
        retrieved_at,
        timezone_name
    )
    VALUES (
        _locality_id,
        _locality,
        _administrative_area_level_2,
        _administrative_area_level_1,
        _country,
        _country_code,
        _formatted_address,
        _latitude,
        _longitude,
        _viewport_low_latitude,
        _viewport_low_longitude,
        _viewport_high_latitude,
        _viewport_high_longitude,
        _place_types,
        _provider,
        _provider_place_id,
        now(),
        _timezone_name
    )
    RETURNING *;
$$;
