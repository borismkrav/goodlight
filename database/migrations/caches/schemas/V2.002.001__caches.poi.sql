-- Relabel `caches.poi` rows that came from Google Places as Nominatim rows.
--
-- The app no longer searches with Google Places, and the provider check in
-- `R__caches.poi.sql` now allows only `nominatim` and `photon`. Cards and
-- plans point at these rows, so they are kept: the name, address, and point
-- stay, the provider becomes `nominatim`, and Google's place id is cleared
-- because it means nothing to Nominatim. `caches.refresh_poi` existed only to
-- refresh Google rows, so it is dropped too.

DROP FUNCTION IF EXISTS caches.refresh_poi(
    text, text, text, text, text, text, text, text, text,
    double precision, double precision,
    double precision, double precision, double precision, double precision,
    text[], text, text
);

UPDATE caches.poi
SET provider = 'nominatim',
    provider_place_id = NULL
WHERE provider = 'google_places';
