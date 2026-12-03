-- `planner.set_person_gear_archived`: archive an item a person owns, or put
-- an archived item back, and return the row.
--
-- `GearService` calls this for the Unarchive button on a gear card, and for
-- Archive and Unarchive in the menu of an item on the Gear screen. An
-- archived item counts as not owned, so it cannot stay the person's default:
-- archiving clears `is_default` in the same update, and no other item becomes
-- the default in its place. `ck_person_gear_default_not_archived` would
-- reject the update otherwise. Unarchiving leaves `is_default` false, so the
-- person picks a default again if they want one. No row comes back when the
-- person does not own the item.
--
-- Archiving also takes the item out of the person's plans, because an
-- archived item counts as not owned and a plan must not list gear the person
-- no longer has. In the same statement, every `owned` kit row of the person's
-- plans for this item that is not already removed gets the status `removed`
-- (the row stays, as `planner.set_plan_gear_status` leaves it). The trigger
-- `tr_plan_gear_delete_shot_plan_gear_on_remove` then deletes the item's rows
-- in `planner.shot_plan_gear`, so no shot keeps it. Rented and borrowed rows of the
-- same catalog item are not the person's gear and are left alone. Unarchiving
-- does not put the kit rows back: the person adds the item to a plan again.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.set_person_gear_archived(uuid, uuid, boolean);

CREATE FUNCTION planner.set_person_gear_archived(
    _person_id    uuid,
    _item_id      uuid,
    _is_archived  boolean
)
RETURNS SETOF planner.person_gear
LANGUAGE sql
AS $$
    WITH changed_person_gear AS (
        UPDATE planner.person_gear
        SET is_archived = _is_archived,
            is_default = CASE
                WHEN _is_archived THEN false
                ELSE planner.person_gear.is_default
            END
        WHERE planner.person_gear.person_id = _person_id
          AND planner.person_gear.item_id = _item_id
        RETURNING *
    ),
    removed_plan_gear AS (
        UPDATE planner.plan_gear
        SET plan_gear_status = 'removed'
        FROM changed_person_gear, planner.plan
        WHERE _is_archived
          AND planner.plan.plan_id = planner.plan_gear.plan_id
          AND planner.plan.person_id = changed_person_gear.person_id
          AND planner.plan_gear.item_id = changed_person_gear.item_id
          AND planner.plan_gear.gear_source = 'owned'
          AND planner.plan_gear.plan_gear_status <> 'removed'
    )
    SELECT * FROM changed_person_gear;
$$;
