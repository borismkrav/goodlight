-- Create `planner.shot_setup`, one row per setup on a plan's shot list.
--
-- A setup is one arrangement of light, camera position, and background that
-- several shots share, such as "Natural light" or "Backlit sunset".
-- Grouping shots by setup means the photographer changes the arrangement once
-- and then takes every shot that needs it. `ShotService` is the only code that
-- writes this table.
--
-- `setup_name` is what the person calls the arrangement. The letter on the
-- screen ("Setup A") is worked out from the setup's place in the list and is
-- never stored, so dragging a setup above another renames both letters without
-- touching a row's name.
--
-- `shot_location_id` is the location the setup is at, a row of
-- `planner.shot_location`, or null when the setup has no location. The name of
-- the place is stored once on that row, so renaming a location changes one row
-- and not every setup under it. The foreign key is in
-- `R__planner.shot_location.sql`, next to the primary key it points at.
--
-- `sequence` is the setup's place under its location, counted from 1. A drag
-- renumbers the setups of every location in one statement, so there is no
-- uniqueness rule on it. The list shows the setups location by location, so
-- `sequence` decides the order only among the setups of one location.
--
-- The primary key and the checks are in `R__planner.shot_setup.sql`. The foreign
-- key to `planner.plan` is in `R__planner.plan.sql`, next to the key it depends
-- on. The foreign key from `planner.shot` to this table is in
-- `R__planner.shot_setup.sql`.

CREATE TABLE IF NOT EXISTS planner.shot_setup (
    shot_setup_id     UUID                     NOT NULL DEFAULT gen_random_uuid(),
    plan_id           UUID                     NOT NULL,
    shot_location_id  UUID                     NULL,
    sequence          INTEGER                  NOT NULL,
    setup_name        TEXT                     NOT NULL,
    created_at        TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
