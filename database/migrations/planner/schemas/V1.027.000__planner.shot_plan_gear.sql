-- Create `planner.shot_plan_gear`, the kit items planned for each shot.
--
-- One row says that one kit item (`planner.plan_gear`) is planned for one shot
-- (`planner.shot`). A shot may need more than one item, such as a lens and a
-- reflector, so the pairs are rows here and not a column on the shot. Both
-- ids have a foreign key that deletes the row when either side is deleted, so
-- a shot never keeps an item that is gone.
--
-- A kit item that the person removes is not deleted from `planner.plan_gear`
-- (the row stays so Claude does not suggest it again), so the foreign key
-- does not fire for it. The trigger `tr_plan_gear_delete_shot_plan_gear_on_remove`
-- (`R__planner.delete_shot_plan_gear_of_removed_plan_gear.sql`) deletes the
-- rows here when an item's status becomes `removed`.
--
-- `sequence` is the item's place in the shot's list, counted from 1, in the
-- order the person picked the items. The view `planner.shots` reads it to
-- return `plan_gear_ids` in that order.
--
-- The primary key, the check, and the index are in
-- `R__planner.shot_plan_gear.sql`. The foreign key to `planner.shot` is in
-- `R__planner.shot.sql`, and the one to `planner.plan_gear` is in
-- `R__planner.plan_gear.sql`, next to the keys they depend on.

CREATE TABLE IF NOT EXISTS planner.shot_plan_gear (
    shot_id       UUID    NOT NULL,
    plan_gear_id  UUID    NOT NULL,
    sequence      INTEGER NOT NULL
);
