-- `caches.insert_poi`: write one landmark and return the row.
--
-- `locality_id` must already exist in `caches.locality`. `poi_name` is the
-- landmark name the user or Claude typed, so a later request can find this
-- row. The other arguments are the geocoder's answer for the landmark: its
-- own name, the address levels below the locality, the area it covers, and
-- which geocoder answered. `retrieved_at` is set here to the time of the
-- insert, which is when the geocoder answered.
--
-- Argument names start with `_` so each value in `VALUES` names the column
-- it fills. A bare name such as `poi_id` would be the column, not the
-- argument.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS caches.insert_poi(
    text, text, text, double precision, double precision
);

DROP FUNCTION IF EXISTS caches.insert_poi(
    text, text, text, text, text, text, text, text, text, text, text,
    double precision, double precision,
    double precision, double precision, double precision, double precision,
    text[], text, text
);

CREATE FUNCTION caches.insert_poi(
    _poi_id                      text,
    _poi_name                    text,
    _locality_id                 text,
    _display_name                text,
    _formatted_address           text,
    _administrative_area_level_2 text,
    _sublocality                 text,
    _neighborhood                text,
    _route                       text,
    _street_number               text,
    _postal_code                 text,
    _latitude                    double precision,
    _longitude                   double precision,
    _viewport_low_latitude       double precision,
    _viewport_low_longitude      double precision,
    _viewport_high_latitude      double precision,
    _viewport_high_longitude     double precision,
    _place_types                 text[],
    _provider                    text,
    _provider_place_id           text
)
RETURNS SETOF caches.poi
LANGUAGE sql
AS $$
    INSERT INTO caches.poi (
        poi_id,
        poi_name,
        locality_id,
        display_name,
        formatted_address,
        administrative_area_level_2,
        sublocality,
        neighborhood,
        route,
        street_number,
        postal_code,
        latitude,
        longitude,
        viewport_low_latitude,
        viewport_low_longitude,
        viewport_high_latitude,
        viewport_high_longitude,
        place_types,
        provider,
        provider_place_id,
        retrieved_at
    )
    VALUES (
        _poi_id,
        _poi_name,
        _locality_id,
        _display_name,
        _formatted_address,
        _administrative_area_level_2,
        _sublocality,
        _neighborhood,
        _route,
        _street_number,
        _postal_code,
        _latitude,
        _longitude,
        _viewport_low_latitude,
        _viewport_low_longitude,
        _viewport_high_latitude,
        _viewport_high_longitude,
        _place_types,
        _provider,
        _provider_place_id,
        now()
    )
    RETURNING *;
$$;
