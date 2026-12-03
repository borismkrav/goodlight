-- `planner.arrange_shots`: save the order of the locations and setups, and which setup each shot is in.
--
-- `ShotService.arrange_shots` calls this through `DbService.call_sp_many` after
-- the person drops a shot, a setup, or a location somewhere new.
--
-- `_location_layout` is a JSON array with one entry per location on the
-- screen, in screen order, in the form
-- `{"shot_location_id": "<uuid or null>", "setup_ids": ["<uuid>", ...]}`. The
-- locations are numbered 1, 2, 3 in that order. Each setup in an entry takes
-- that entry's location and its place in the entry's `setup_ids`, counted from
-- 1, which is how a setup dragged into another location changes location. A
-- null `shot_location_id` is the group of setups that have no location.
--
-- `_shot_layout` is a JSON array with one entry per group of shots on the
-- screen, in the form `{"shot_setup_id": "<uuid or null>", "shot_ids": ["<uuid>", ...]}`.
-- A null `shot_setup_id` is the group of unassigned shots. Each shot in a
-- group takes that group's setup and its place in the group's `shot_ids`,
-- counted from 1. Doing the locations, the setups, and the shots in one
-- statement means a drag is saved completely or not at all.
--
-- A shot the layout does not name (a removed one) keeps its setup and number.
-- The row filters on `plan_id` stop a row of another plan from being moved if
-- its id is sent by mistake. Only the ids of the shots the layout placed are
-- returned, in no particular order. The caller reads the list again for the
-- display order, so the shots themselves are not read back through the view
-- `planner.shots`, which would also gather every shot's kit items for nothing.
--
-- A shot dragged into another setup changes which setup block on the shoot day
-- it belongs to, so after the update `planner.sync_setup_blocks_with_shots`
-- moves its block to the end of the new setup's block, or adds one there when
-- the shot had none. The function is `plpgsql` because it runs the update, the
-- sync, and the read in order, and calls a function that Flyway creates after
-- this one (repeatable scripts run in alphabetical order).
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.arrange_shots(uuid, jsonb, jsonb);

CREATE FUNCTION planner.arrange_shots(
    _plan_id           uuid,
    _location_layout   jsonb,
    _shot_layout       jsonb
)
RETURNS TABLE (shot_id uuid)
LANGUAGE plpgsql
AS $$
BEGIN
    WITH location_groups AS (
        SELECT
            NULLIF(layout_group ->> 'shot_location_id', '')::uuid AS shot_location_id,
            layout_entry.place_in_layout::integer AS new_sequence,
            layout_group -> 'setup_ids' AS setup_ids
        FROM jsonb_array_elements(_location_layout)
            WITH ORDINALITY AS layout_entry (layout_group, place_in_layout)
    ),
    renumbered_locations AS (
        UPDATE planner.shot_location
        SET sequence = location_groups.new_sequence
        FROM location_groups
        WHERE planner.shot_location.shot_location_id = location_groups.shot_location_id
          AND planner.shot_location.plan_id = _plan_id
        RETURNING planner.shot_location.shot_location_id
    ),
    setup_placements AS (
        SELECT
            setup_entry.setup_id_text::uuid AS shot_setup_id,
            location_groups.shot_location_id,
            setup_entry.place_in_location::integer AS new_sequence
        FROM location_groups
        CROSS JOIN LATERAL jsonb_array_elements_text(location_groups.setup_ids)
            WITH ORDINALITY AS setup_entry (setup_id_text, place_in_location)
    ),
    placed_setups AS (
        UPDATE planner.shot_setup
        SET shot_location_id = setup_placements.shot_location_id,
            sequence = setup_placements.new_sequence
        FROM setup_placements
        WHERE planner.shot_setup.shot_setup_id = setup_placements.shot_setup_id
          AND planner.shot_setup.plan_id = _plan_id
        RETURNING planner.shot_setup.shot_setup_id
    ),
    shot_placements AS (
        SELECT
            shot_entry.shot_id_text::uuid AS shot_id,
            NULLIF(layout_group ->> 'shot_setup_id', '')::uuid AS shot_setup_id,
            shot_entry.place_in_group::integer AS new_sequence
        FROM jsonb_array_elements(_shot_layout) AS layout_group
        CROSS JOIN LATERAL jsonb_array_elements_text(layout_group -> 'shot_ids')
            WITH ORDINALITY AS shot_entry (shot_id_text, place_in_group)
    )
    UPDATE planner.shot
    SET shot_setup_id = shot_placements.shot_setup_id,
        sequence = shot_placements.new_sequence
    FROM shot_placements
    WHERE planner.shot.shot_id = shot_placements.shot_id
      AND planner.shot.plan_id = _plan_id;

    PERFORM planner.sync_setup_blocks_with_shots(_plan_id);

    RETURN QUERY
    SELECT planner.shot.shot_id
    FROM planner.shot
    WHERE planner.shot.plan_id = _plan_id
      AND planner.shot.shot_id::text IN (
          SELECT jsonb_array_elements_text(layout_group -> 'shot_ids')
          FROM jsonb_array_elements(_shot_layout) AS layout_group
      );
END;
$$;
