-- `planner.insert_shot`: add one shot to the end of its setup on a plan's shot list, and return it.
--
-- `ShotService` calls this through `DbService.call_sp_one` when the person adds
-- a shot, or when Claude suggests one. The new shot takes the next number
-- inside its setup (the highest `sequence` of that setup plus one, or 1 for the
-- first shot), so a new shot never lands between two shots the person already
-- ordered. `_shot_setup_id` null means the shot is not in a setup, and then the
-- number counts the plan's other unassigned shots.
-- `_shot_setup_id` and every id in `_plan_gear_ids` must be rows of the same
-- plan; the service checks that before calling, because a foreign key cannot
-- compare plans. `_plan_gear_ids` is the list of kit items planned for the
-- shot, empty for none, without repeats. Each one becomes a row of
-- `planner.shot_plan_gear`, numbered in the order of the list.
-- `_pose` and `_lighting` are optional notes. Neither schedules the shot: its
-- place on the shoot day is a row of `planner.timeline_entry`.
--
-- When the shot is accepted and its setup is already on the shoot day, the
-- shot needs a block there too, because a setup block is exactly its shots.
-- `planner.sync_setup_blocks_with_shots` adds a 5-minute block at the end of the
-- setup and grows the setup block to cover it.
--
-- The function is `plpgsql` because the kit rows need the id of the shot just
-- inserted. The returned row is read from the view `planner.shots` afterwards,
-- so it already has them.
--
-- Argument names start with `_` so a name such as `_plan_id` is the
-- argument and `plan_id` is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.insert_shot(uuid, text, text, text, uuid, text);
DROP FUNCTION IF EXISTS planner.insert_shot(uuid, uuid, text, text, text, text, uuid[], text);
DROP FUNCTION IF EXISTS planner.insert_shot(uuid, uuid, text, text, text, time, uuid[], text);
DROP FUNCTION IF EXISTS planner.insert_shot(uuid, uuid, text, text, text, integer, text, text, uuid[], text);
DROP FUNCTION IF EXISTS planner.insert_shot(uuid, uuid, text, text, text, text, text, uuid[], text);

CREATE FUNCTION planner.insert_shot(
    _plan_id        uuid,
    _shot_setup_id  uuid,
    _title          text,
    _description    text,
    _shot_type      text,
    _pose           text,
    _lighting       text,
    _plan_gear_ids  uuid[],
    _shot_status    text
)
RETURNS SETOF planner.shots
LANGUAGE plpgsql
AS $$
DECLARE
    inserted_shot_id  uuid;
BEGIN
    INSERT INTO planner.shot (
        plan_id,
        shot_setup_id,
        sequence,
        title,
        description,
        shot_type,
        pose,
        lighting,
        shot_status
    )
    SELECT
        _plan_id,
        _shot_setup_id,
        COALESCE(MAX(planner.shot.sequence), 0) + 1,
        _title,
        _description,
        _shot_type,
        _pose,
        _lighting,
        _shot_status
    FROM planner.shot
    WHERE planner.shot.plan_id = _plan_id
      AND planner.shot.shot_setup_id IS NOT DISTINCT FROM _shot_setup_id
    RETURNING planner.shot.shot_id INTO inserted_shot_id;

    INSERT INTO planner.shot_plan_gear (shot_id, plan_gear_id, sequence)
    SELECT inserted_shot_id, planned_item.plan_gear_id, planned_item.place_in_list
    FROM unnest(_plan_gear_ids) WITH ORDINALITY AS planned_item (plan_gear_id, place_in_list);

    PERFORM planner.sync_setup_blocks_with_shots(_plan_id);

    RETURN QUERY
    SELECT planner.shots.*
    FROM planner.shots
    WHERE planner.shots.shot_id = inserted_shot_id;
END;
$$;
