-- Create `caches.locality`, one row per resolved locality.
--
-- A locality is a city or a town: the level of an address that Google Places
-- calls `locality`. The column names follow Google's address component types
-- (`locality`, `administrative_area_level_1`, `administrative_area_level_2`,
-- `country`), so a Google result maps onto a row without renaming, and the
-- Nominatim adapter translates its own keys into these names once.
--
-- The first resolution of a locality inserts the row, including the timezone
-- computed from its coordinates. A later resolution of the same locality reads
-- `timezone_name` from this row. `administrative_area_level_1` is the state or
-- province, and is null when the address has none. `administrative_area_level_2`
-- is the county. `country_code` is the two-letter code.
--
-- `formatted_address`, the four `viewport_` columns, `place_types`, and
-- `provider_place_id` describe the geocoder result for the locality itself.
-- They are null when the row was created from a landmark's address, because
-- then the geocoder result was the landmark, not the locality. The viewport is
-- the rectangle the place covers: `low` is the south-west corner and `high` is
-- the north-east corner, the same names Google uses. A later search can limit
-- itself to that rectangle.
--
-- `provider` names the geocoder the row came from (`nominatim` or
-- `google_places`), and `provider_place_id` is that geocoder's id for the
-- place. `retrieved_at` is when the geocoder answered. Google's terms allow
-- its coordinates to be kept for 30 days, so a Google row has to be refreshed
-- from this time.
--
-- `photo_url` and `photo_looked_up_at` hold the locality's reference photo
-- from Wikimedia Commons. A null `photo_looked_up_at` means no lookup has run.
-- A set `photo_looked_up_at` with a null `photo_url` means the lookup ran and
-- found nothing.

CREATE TABLE IF NOT EXISTS caches.locality (
    locality_id                 VARCHAR(32)      NOT NULL,
    locality                    TEXT             NOT NULL,
    administrative_area_level_2 TEXT             NULL,
    administrative_area_level_1 TEXT             NULL,
    country                     TEXT             NOT NULL,
    country_code                VARCHAR(2)       NOT NULL,
    formatted_address           TEXT             NULL,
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
    timezone_name               TEXT             NOT NULL,
    photo_url                   TEXT             NULL,
    photo_looked_up_at          TIMESTAMPTZ      NULL
);
