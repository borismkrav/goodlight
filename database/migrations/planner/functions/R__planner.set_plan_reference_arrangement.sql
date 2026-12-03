-- `planner.set_plan_reference_arrangement`: save the order of the folders and which folder each picture is in.
--
-- `PlanReferenceService.arrange_board` calls this through
-- `DbService.call_sp_many` after the person drops a picture or a folder
-- somewhere new on the Moodboard tab. `_folder_ids` is the new order of the
-- plan's folders; they become 1, 2, 3 in that order.
-- `_reference_groups` is a JSON array with one entry per group of pictures on
-- the screen, in the form
-- `{"plan_reference_folder_id": "<uuid or null>", "plan_reference_ids": ["<uuid>", ...]}`.
-- A null folder id is the group of unsorted pictures. Each picture in a group
-- takes that group's folder and its place in the group's `plan_reference_ids`,
-- counted from 1. Doing the folders and the pictures in one statement means a
-- drag is saved completely or not at all.
--
-- The row filters on `plan_id` stop a folder or a picture of another plan from
-- being moved if its id is sent by mistake. `UPDATE` does not change
-- `updated_at`, because that column records caption and tag edits, and moving a
-- picture is not one. The updated pictures are returned in no particular order,
-- so the caller reads the list again for the display order.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.set_plan_reference_arrangement(uuid, uuid[], jsonb);

CREATE FUNCTION planner.set_plan_reference_arrangement(
    _plan_id            uuid,
    _folder_ids         uuid[],
    _reference_groups   jsonb
)
RETURNS SETOF planner.plan_reference
LANGUAGE sql
AS $$
    WITH renumbered_folders AS (
        UPDATE planner.plan_reference_folder
        SET sort_position = array_position(_folder_ids, planner.plan_reference_folder.plan_reference_folder_id)
        WHERE planner.plan_reference_folder.plan_id = _plan_id
          AND planner.plan_reference_folder.plan_reference_folder_id = ANY (_folder_ids)
        RETURNING planner.plan_reference_folder.plan_reference_folder_id
    ),
    placements AS (
        SELECT
            reference_entry.plan_reference_id_text::uuid AS plan_reference_id,
            NULLIF(reference_group ->> 'plan_reference_folder_id', '')::uuid AS plan_reference_folder_id,
            reference_entry.place_in_group::integer AS new_sort_position
        FROM jsonb_array_elements(_reference_groups) AS reference_group
        CROSS JOIN LATERAL jsonb_array_elements_text(reference_group -> 'plan_reference_ids')
            WITH ORDINALITY AS reference_entry (plan_reference_id_text, place_in_group)
    )
    UPDATE planner.plan_reference
    SET plan_reference_folder_id = placements.plan_reference_folder_id,
        sort_position = placements.new_sort_position
    FROM placements
    WHERE planner.plan_reference.plan_reference_id = placements.plan_reference_id
      AND planner.plan_reference.plan_id = _plan_id
    RETURNING planner.plan_reference.*;
$$;
