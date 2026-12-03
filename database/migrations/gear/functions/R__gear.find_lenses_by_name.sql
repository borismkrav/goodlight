-- `gear.find_lenses_by_name`: return lenses whose name resembles the text.
--
-- `GearReviewService` calls this with the maker and model a
-- person typed, such as "sigma 35mm art", to decide whether the lens is
-- already in the catalog. Each lens is scored from 0 to 1 with `pg_trgm`'s
-- `similarity`, and the score is the best of the lens's own name and each
-- of its aliases, with and without the maker in front. A score of 1 means
-- the text equals a stored name ignoring case. Rows scoring below
-- `_minimum_similarity` are dropped. The best twenty come back, highest
-- score first. The limit is higher than for cameras because one lens name
-- can be stored once per mount, and the Python side has to see every mount
-- before it chooses one.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP lines come first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS gear.find_lenses_by_name(text, double precision);

CREATE FUNCTION gear.find_lenses_by_name(
    _search_text         text,
    _minimum_similarity  double precision
)
RETURNS TABLE (
    item_id              uuid,
    maker                text,
    model                text,
    model_aliases        text[],
    mount_id             uuid,
    mount_name           text,
    crop_factor          numeric,
    focal_length_min_mm  numeric,
    focal_length_max_mm  numeric,
    max_aperture         numeric,
    filter_thread_mm     numeric,
    record_status        text,
    record_source        text,
    match_score          real
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        scored_lens.item_id,
        scored_lens.maker,
        scored_lens.model,
        scored_lens.model_aliases,
        scored_lens.mount_id,
        scored_lens.mount_name,
        scored_lens.crop_factor,
        scored_lens.focal_length_min_mm,
        scored_lens.focal_length_max_mm,
        scored_lens.max_aperture,
        scored_lens.filter_thread_mm,
        scored_lens.record_status,
        scored_lens.record_source,
        scored_lens.match_score
    FROM (
        SELECT
            gear.lens.item_id,
            gear.lens.maker,
            gear.lens.model,
            gear.lens.model_aliases,
            gear.lens.mount_id,
            gear.mount.mount_name,
            gear.lens.crop_factor,
            gear.lens.focal_length_min_mm,
            gear.lens.focal_length_max_mm,
            gear.lens.max_aperture,
            gear.lens.filter_thread_mm,
            gear.lens.record_status::text AS record_status,
            gear.lens.record_source::text AS record_source,
            GREATEST(
                similarity(lower(gear.lens.maker || ' ' || gear.lens.model), lower(_search_text)),
                COALESCE((
                    SELECT MAX(GREATEST(
                        similarity(lower(lens_alias), lower(_search_text)),
                        similarity(lower(gear.lens.maker || ' ' || lens_alias), lower(_search_text))
                    ))
                    FROM unnest(gear.lens.model_aliases) AS lens_alias
                ), 0)
            )::real AS match_score
        FROM gear.lens
        JOIN gear.mount ON gear.mount.mount_id = gear.lens.mount_id
    ) AS scored_lens
    WHERE scored_lens.match_score >= _minimum_similarity
    ORDER BY scored_lens.match_score DESC, scored_lens.maker, scored_lens.model, scored_lens.mount_name
    LIMIT 20;
$$;
