-- `planner.get_person_gear`: return the row that says a person owns one item,
-- or no row.
--
-- `GearService` calls this when the person presses Save on a gear card, to
-- find out whether they already own the item in an archived state. Saving
-- must not bring an archived item back without saying so, so the card offers
-- Unarchive instead. No row means the person does not own the item.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.get_person_gear(uuid, uuid);

CREATE FUNCTION planner.get_person_gear(
    _person_id  uuid,
    _item_id    uuid
)
RETURNS SETOF planner.person_gear
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.person_gear
    WHERE planner.person_gear.person_id = _person_id
      AND planner.person_gear.item_id = _item_id;
$$;
