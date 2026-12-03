-- `planner.duplicate_shot`: copy one accepted shot to the place right after it, and return the copy.
--
-- `ShotService.duplicate_shot` calls this through
-- `DbService.call_sp_one_or_none` when the person picks Duplicate in a shot's
-- menu. The copy goes into the same setup as the original, directly below it:
-- every later shot of that setup moves down one place first, so the copy
-- takes the place the next shot had. The copy keeps the title, notes, shot
-- type, pose and lighting notes, and kit items (its own rows in
-- `planner.shot_plan_gear`), and gets its own copy of the reference
-- picture, so removing the picture from one shot leaves the other's in place.
-- The original's block on the shoot day stays with the original. When the setup
-- is on the shoot day, a setup block is exactly its shots, so
-- `planner.sync_setup_blocks_with_shots` adds a 5-minute block for the copy at
-- the end of the setup. Its shoot-day status starts at `planned`, because the copy has not been taken yet, and it is
-- `accepted`, because the person made it.
--
-- Only an accepted shot of `_plan_id` is copied. A suggestion, a removed shot,
-- or a shot id from another plan copies nothing and returns no row, which the
-- service reports as a missing shot. The function is `plpgsql` because the
-- later steps need the original row and the new copy held in variables.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.duplicate_shot(uuid, uuid);

CREATE FUNCTION planner.duplicate_shot(
    _plan_id  uuid,
    _shot_id  uuid
)
RETURNS SETOF planner.shots
LANGUAGE plpgsql
AS $$
DECLARE
    original_shot  planner.shot;
    copied_shot    planner.shot;
BEGIN
    SELECT *
    INTO original_shot
    FROM planner.shot
    WHERE planner.shot.plan_id = _plan_id
      AND planner.shot.shot_id = _shot_id
      AND planner.shot.shot_status = 'accepted';

    IF NOT FOUND THEN
        RETURN;
    END IF;

    UPDATE planner.shot
    SET sequence = planner.shot.sequence + 1
    WHERE planner.shot.plan_id = _plan_id
      AND planner.shot.shot_setup_id IS NOT DISTINCT FROM original_shot.shot_setup_id
      AND planner.shot.sequence > original_shot.sequence;

    INSERT INTO planner.shot (
        plan_id,
        shot_setup_id,
        sequence,
        title,
        description,
        shot_type,
        pose,
        lighting,
        capture_status,
        shot_status,
        reference_image_updated_at
    )
    VALUES (
        original_shot.plan_id,
        original_shot.shot_setup_id,
        original_shot.sequence + 1,
        original_shot.title,
        original_shot.description,
        original_shot.shot_type,
        original_shot.pose,
        original_shot.lighting,
        'planned',
        'accepted',
        original_shot.reference_image_updated_at
    )
    RETURNING * INTO copied_shot;

    INSERT INTO planner.shot_reference_image (shot_id, image_bytes)
    SELECT copied_shot.shot_id, planner.shot_reference_image.image_bytes
    FROM planner.shot_reference_image
    WHERE planner.shot_reference_image.shot_id = original_shot.shot_id;

    INSERT INTO planner.shot_plan_gear (shot_id, plan_gear_id, sequence)
    SELECT copied_shot.shot_id, planner.shot_plan_gear.plan_gear_id, planner.shot_plan_gear.sequence
    FROM planner.shot_plan_gear
    WHERE planner.shot_plan_gear.shot_id = original_shot.shot_id;

    PERFORM planner.sync_setup_blocks_with_shots(_plan_id);

    RETURN QUERY
    SELECT planner.shots.*
    FROM planner.shots
    WHERE planner.shots.shot_id = copied_shot.shot_id;
END;
$$;
