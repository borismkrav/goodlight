-- `planner.insert_plan_gear`: add one item to a plan's gear list, and return it.
--
-- `PlanGearService` calls this through `DbService.call_sp_one` when Claude
-- suggests an item or the person adds one. A catalog item has an `_item_id`,
-- and its `_gear_type` must match the catalog row, or the foreign key
-- `fk_plan_gear_item` rejects the insert. An item with no catalog row has a
-- null `_item_id`, a `_gear_type` of `other` or the type the person chose,
-- and a source of `rented` or `borrowed`. `_display_name` is the name the plan
-- keeps, copied by the caller from the catalog or typed by the person.
-- `_rental_cost` and `_rental_currency` are both null, or both set for a
-- rented item. The table's checks reject every other combination.
--
-- Argument names start with `_` so a name such as `_plan_id` is the
-- argument and `plan_id` is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.insert_plan_gear(
    uuid, uuid, text, text, text, numeric, text, text
);

CREATE FUNCTION planner.insert_plan_gear(
    _plan_id           uuid,
    _item_id           uuid,
    _gear_type         text,
    _display_name      text,
    _gear_source       text,
    _rental_cost       numeric,
    _rental_currency   text,
    _plan_gear_status  text
)
RETURNS SETOF planner.plan_gear
LANGUAGE sql
AS $$
    INSERT INTO planner.plan_gear (
        plan_id,
        item_id,
        gear_type,
        display_name,
        gear_source,
        rental_cost,
        rental_currency,
        plan_gear_status
    )
    VALUES (
        _plan_id,
        _item_id,
        _gear_type,
        _display_name,
        _gear_source,
        _rental_cost,
        _rental_currency,
        _plan_gear_status
    )
    RETURNING *;
$$;
