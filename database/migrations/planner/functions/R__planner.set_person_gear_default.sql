-- `planner.set_person_gear_default`: make an item the person's default of its
-- gear type, or stop it being the default, and return the row.
--
-- `GearService` calls this for Make Default and Remove Default on the Gear
-- screen. A person has at most one default camera, one default lens, and one
-- default adapter, which `uq_person_gear_default_per_gear_type` enforces.
-- That index is checked as each row changes, so making an item the default
-- first clears the old default of the same gear type and then sets the new
-- one, in two statements of one call. An archived item counts as not owned
-- and cannot be the default: when the item is archived or not owned,
-- nothing changes, not even the old default, and no row comes back. Removing
-- the default leaves the person with no default of that type, because no
-- other item takes its place.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.set_person_gear_default(uuid, uuid, boolean);

CREATE FUNCTION planner.set_person_gear_default(
    _person_id   uuid,
    _item_id     uuid,
    _is_default  boolean
)
RETURNS SETOF planner.person_gear
LANGUAGE sql
AS $$
    UPDATE planner.person_gear AS old_default
    SET is_default = false
    FROM planner.person_gear AS new_default
    WHERE _is_default
      AND new_default.person_id = _person_id
      AND new_default.item_id = _item_id
      AND NOT new_default.is_archived
      AND old_default.person_id = _person_id
      AND old_default.gear_type = new_default.gear_type
      AND old_default.item_id <> _item_id
      AND old_default.is_default;

    UPDATE planner.person_gear
    SET is_default = _is_default
    WHERE planner.person_gear.person_id = _person_id
      AND planner.person_gear.item_id = _item_id
      AND NOT planner.person_gear.is_archived
    RETURNING *;
$$;
