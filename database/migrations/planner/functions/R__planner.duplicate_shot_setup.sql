-- `planner.duplicate_shot_setup`: copy one setup and its accepted shots to the place right after it, and return the copy.
--
-- `ShotService.duplicate_shot_setup` calls this through
-- `DbService.call_sp_one_or_none` when the person picks Duplicate in a setup's
-- menu, to plan a variation of a whole arrangement (for example the same shots
-- in different light) without typing every shot again. The copy has the same
-- name and the same location as the original, and takes the place directly
-- below it: every later setup of that location moves down one place first, so
-- the copy takes the place the next setup had.
--
-- Every accepted shot of the original is copied into the new setup, in the
-- same order. Each copy keeps the title, notes, shot type,
-- pose and lighting notes, and kit items (its own rows in
-- `planner.shot_plan_gear`), gets its own copy of the reference picture, and
-- starts at `planned`, exactly as `planner.duplicate_shot` does for one shot. A
-- suggestion stays with the original, because it is Claude's proposal and not
-- yet part of the plan. Nothing on the shoot day is copied: the original's
-- blocks stay with the original, and the person places the copy themselves.
--
-- Only a setup of `_plan_id` is copied. A setup id from another plan copies
-- nothing and returns no row, which the service reports as a missing setup. The
-- function is `plpgsql` because the later steps need the original rows and the
-- new copies held in variables, and one shot is copied at a time in a loop.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.duplicate_shot_setup(uuid, uuid);

CREATE FUNCTION planner.duplicate_shot_setup(
    _plan_id        uuid,
    _shot_setup_id  uuid
)
RETURNS SETOF planner.shot_setup
LANGUAGE plpgsql
AS $$
DECLARE
    original_setup  planner.shot_setup;
    copied_setup    planner.shot_setup;
    original_shot   planner.shot;
    copied_shot     planner.shot;
BEGIN
    SELECT *
    INTO original_setup
    FROM planner.shot_setup
    WHERE planner.shot_setup.plan_id = _plan_id
      AND planner.shot_setup.shot_setup_id = _shot_setup_id;

    IF NOT FOUND THEN
        RETURN;
    END IF;

    UPDATE planner.shot_setup
    SET sequence = planner.shot_setup.sequence + 1
    WHERE planner.shot_setup.plan_id = _plan_id
      AND planner.shot_setup.shot_location_id IS NOT DISTINCT FROM original_setup.shot_location_id
      AND planner.shot_setup.sequence > original_setup.sequence;

    INSERT INTO planner.shot_setup (
        plan_id,
        shot_location_id,
        sequence,
        setup_name
    )
    VALUES (
        original_setup.plan_id,
        original_setup.shot_location_id,
        original_setup.sequence + 1,
        original_setup.setup_name
    )
    RETURNING * INTO copied_setup;

    FOR original_shot IN
        SELECT *
        FROM planner.shot
        WHERE planner.shot.plan_id = _plan_id
          AND planner.shot.shot_setup_id = original_setup.shot_setup_id
          AND planner.shot.shot_status = 'accepted'
        ORDER BY planner.shot.sequence, planner.shot.created_at, planner.shot.shot_id
    LOOP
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
            copied_setup.shot_setup_id,
            original_shot.sequence,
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
    END LOOP;

    RETURN NEXT copied_setup;
END;
$$;
