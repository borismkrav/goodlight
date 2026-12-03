-- Create `caches.poi`, one row per resolved landmark.
--
-- A poi (point of interest) is a named place such as a bridge, a park, or a
-- neighborhood. `locality_id` is the `caches.locality` row for the locality on
-- that landmark's address. The foreign key itself is added in
-- `R__caches.locality.sql`, next to the primary key it references.
--
-- `poi_name` is the name the user or Claude typed, so the next request with
-- that name finds this row. `display_name` is the name the geocoder gave the
-- place, such as "Brooklyn Bridge Park" for a request of "brooklyn bridge park".
--
-- The address columns are the levels below and beside the locality, named
-- after Google's address component types: `sublocality` is a borough or
-- district such as Brooklyn, `neighborhood` is a named area such as DUMBO,
-- `administrative_area_level_2` is the county, then `route` (the street),
-- `street_number`, and `postal_code`. The locality, state, and country are on
-- the `caches.locality` row, so they are stored once. The county is stored
-- here as well, because a county can sit inside a locality: Brooklyn is Kings
-- County, inside New York City.
--
-- The four `viewport_` columns are the rectangle the place covers (`low` is
-- the south-west corner, `high` the north-east corner), so a later search
-- for spots inside a park or a neighborhood can limit itself to it.
-- `place_types` are the geocoder's own words for what the place is, such as
-- `{man_made,bridge}` from Nominatim. `provider`, `provider_place_id`, and
-- `retrieved_at` say which geocoder answered, its id for the place, and when.
--
-- `photo_url` and `photo_looked_up_at` hold the reference photo found on
-- Wikimedia Commons. A null `photo_looked_up_at` means no lookup has run. A
-- set `photo_looked_up_at` with a null `photo_url` means the lookup ran and
-- found nothing.

CREATE TABLE IF NOT EXISTS caches.poi (
    poi_id                      VARCHAR(32)      NOT NULL,
    poi_name                    TEXT             NOT NULL,
    locality_id                 VARCHAR(32)      NOT NULL,
    display_name                TEXT             NULL,
    formatted_address           TEXT             NULL,
    administrative_area_level_2 TEXT             NULL,
    sublocality                 TEXT             NULL,
    neighborhood                TEXT             NULL,
    route                       TEXT             NULL,
    street_number               TEXT             NULL,
    postal_code                 TEXT             NULL,
    latitude                    DOUBLE PRECISION NOT NULL,
    longitude                   DOUBLE PRECISION NOT NULL,
    viewport_low_latitude       DOUBLE PRECISION NULL,
    viewport_low_longitude      DOUBLE PRECISION NULL,
    viewport_high_latitude      DOUBLE PRECISION NULL,
    viewport_high_longitude     DOUBLE PRECISION NULL,
    place_types                 TEXT[]           NOT NULL DEFAULT '{}',
    provider                    VARCHAR(32)      NOT NULL,
    provider_place_id           TEXT             NULL,
    retrieved_at                TIMESTAMPTZ      NOT NULL DEFAULT now(),
    photo_url                   TEXT             NULL,
    photo_looked_up_at          TIMESTAMPTZ      NULL
);
