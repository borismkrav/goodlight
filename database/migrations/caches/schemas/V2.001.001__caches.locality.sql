-- Relabel `caches.locality` rows that came from Google Places as Nominatim rows.
--
-- The app no longer searches with Google Places, and the provider check in
-- `R__caches.locality.sql` now allows only `nominatim` and `photon`. Plans
-- point at these rows, so they are kept: the name, point, and timezone stay,
-- the provider becomes `nominatim`, and Google's place id is cleared because
-- it means nothing to Nominatim. `caches.refresh_locality` existed only to
-- refresh Google rows after 30 days, so it is dropped too.

DROP FUNCTION IF EXISTS caches.refresh_locality(
    text, text, text, double precision, double precision,
    double precision, double precision, double precision, double precision,
    text[], text, text
);

UPDATE caches.locality
SET provider = 'nominatim',
    provider_place_id = NULL
WHERE provider = 'google_places';
