-- `planner.upsert_person_gear`: record that a person owns an item.
--
-- A new item gets a row with the stated quantity, not the default, and not
-- archived. Its `gear_type` is copied from `gear.item`, so the caller cannot
-- pass a type that disagrees with the catalog. An item the person already
-- owns keeps its row, its default flag, and its archive flag, and only the
-- quantity is replaced by the new number. The person said how many copies
-- they have now, so the stored number follows the latest answer instead of
-- adding to the old one. Saving never unarchives an item: `GearService`
-- checks for an archived copy first and offers Unarchive instead, so the
-- person always sees that they are bringing back an existing item. An
-- `item_id` that is not in `gear.item` raises an error instead of returning
-- an empty row.
--
-- This function is `plpgsql`, not `sql`. A `sql` function is checked when it
-- is created, and `ON CONFLICT (person_id, item_id)` needs `pk_person_gear`,
-- which a repeatable script creates after the functions. `plpgsql` checks the
-- statement when the function runs.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.upsert_person_gear(uuid, uuid, integer);

CREATE FUNCTION planner.upsert_person_gear(
    _person_id  uuid,
    _item_id    uuid,
    _quantity   integer
)
RETURNS SETOF planner.person_gear
LANGUAGE plpgsql
AS $$
DECLARE
    stored_person_gear planner.person_gear;
BEGIN
    INSERT INTO planner.person_gear (person_id, item_id, gear_type, quantity)
    SELECT _person_id, gear.item.item_id, gear.item.gear_type, _quantity
    FROM gear.item
    WHERE gear.item.item_id = _item_id
    ON CONFLICT (person_id, item_id)
    DO UPDATE SET quantity = EXCLUDED.quantity
    RETURNING * INTO stored_person_gear;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'gear.item has no row with item_id %', _item_id;
    END IF;

    RETURN NEXT stored_person_gear;
END;
$$;
