-- `gear.find_cameras_by_name`: return cameras whose name resembles the text.
--
-- `GearReviewService` calls this with the maker and model a
-- person typed, such as "canon r5", to decide whether the body is already
-- in the catalog. Each camera is scored from 0 to 1 with `pg_trgm`'s
-- `similarity`, and the score is the best of the camera's own name and
-- each of its aliases, with and without the maker in front. A score of 1
-- means the text equals a stored name ignoring case. Rows scoring below
-- `_minimum_similarity` are dropped. The best ten come back, highest score
-- first, so the Python side can compare the top two scores before it
-- chooses one.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP lines come first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS gear.find_cameras_by_name(text, double precision);

CREATE FUNCTION gear.find_cameras_by_name(
    _search_text         text,
    _minimum_similarity  double precision
)
RETURNS TABLE (
    item_id        uuid,
    maker          text,
    model          text,
    model_aliases  text[],
    mount_id       uuid,
    mount_name     text,
    crop_factor    numeric,
    record_status  text,
    record_source  text,
    match_score    real
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        scored_camera.item_id,
        scored_camera.maker,
        scored_camera.model,
        scored_camera.model_aliases,
        scored_camera.mount_id,
        scored_camera.mount_name,
        scored_camera.crop_factor,
        scored_camera.record_status,
        scored_camera.record_source,
        scored_camera.match_score
    FROM (
        SELECT
            gear.camera.item_id,
            gear.camera.maker,
            gear.camera.model,
            gear.camera.model_aliases,
            gear.camera.mount_id,
            gear.mount.mount_name,
            gear.camera.crop_factor,
            gear.camera.record_status::text AS record_status,
            gear.camera.record_source::text AS record_source,
            GREATEST(
                similarity(lower(gear.camera.maker || ' ' || gear.camera.model), lower(_search_text)),
                COALESCE((
                    SELECT MAX(GREATEST(
                        similarity(lower(camera_alias), lower(_search_text)),
                        similarity(lower(gear.camera.maker || ' ' || camera_alias), lower(_search_text))
                    ))
                    FROM unnest(gear.camera.model_aliases) AS camera_alias
                ), 0)
            )::real AS match_score
        FROM gear.camera
        JOIN gear.mount ON gear.mount.mount_id = gear.camera.mount_id
    ) AS scored_camera
    WHERE scored_camera.match_score >= _minimum_similarity
    ORDER BY scored_camera.match_score DESC, scored_camera.maker, scored_camera.model
    LIMIT 10;
$$;
