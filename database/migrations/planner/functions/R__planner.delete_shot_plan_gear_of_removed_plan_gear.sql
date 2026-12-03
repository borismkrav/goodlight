-- `planner.delete_shot_plan_gear_of_removed_plan_gear`: take a kit item off every shot once its status becomes `removed`.
--
-- A shot may plan any kit item that is not removed: an accepted one, or one
-- Claude suggested that the person has not answered yet. When the person
-- dismisses a suggestion or removes an item, its row in `planner.plan_gear`
-- stays stored with the status `removed`, so Claude does not suggest it again.
-- The foreign key from `planner.shot_plan_gear` only fires when the kit row is
-- deleted, so it would leave the shots pointing at an item that is no longer on
-- the kit list.
--
-- The trigger `tr_plan_gear_delete_shot_plan_gear_on_remove` runs this function
-- after every update that moves a row of `planner.plan_gear` to `removed`, and
-- the function deletes that item's rows in `planner.shot_plan_gear`. The shots
-- themselves stay; they only lose the item. Because the rule sits on the table,
-- every statement that removes a kit item follows it:
-- `planner.set_plan_gear_status` (Dismiss and Remove on the Kit tab) and
-- `planner.set_person_gear_archived` (archiving an owned item) do not repeat it.
-- Accepting a suggestion, or putting a removed row back, does not fire it, so
-- accepting keeps the shots' links.
--
-- A trigger is a rule Postgres runs by itself when a row changes. The trigger
-- is created here, next to its function, and not in
-- `R__planner.plan_gear.sql`, so this file depends only on tables: it drops the
-- trigger before the function it calls and creates both again, and a change to
-- either file never needs the other to run first.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP TRIGGER IF EXISTS tr_plan_gear_delete_shot_plan_gear_on_remove ON planner.plan_gear;
DROP FUNCTION IF EXISTS planner.delete_shot_plan_gear_of_removed_plan_gear();

CREATE FUNCTION planner.delete_shot_plan_gear_of_removed_plan_gear()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    DELETE FROM planner.shot_plan_gear
    WHERE planner.shot_plan_gear.plan_gear_id = NEW.plan_gear_id;
    RETURN NULL;
END;
$$;

CREATE TRIGGER tr_plan_gear_delete_shot_plan_gear_on_remove
    AFTER UPDATE OF plan_gear_status ON planner.plan_gear
    FOR EACH ROW
    WHEN (NEW.plan_gear_status = 'removed' AND OLD.plan_gear_status <> 'removed')
    EXECUTE FUNCTION planner.delete_shot_plan_gear_of_removed_plan_gear();
