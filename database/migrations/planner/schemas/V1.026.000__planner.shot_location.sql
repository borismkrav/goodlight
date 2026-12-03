-- Create `planner.shot_location`, one row per location on a plan's shot list.
--
-- A location is a physical place the photographer will shoot at, such as
-- "Rooftop" or "Harbor steps". The Shots tab groups setups under their
-- location, and a location may hold no setup yet, so the person can list the
-- places first and plan what to shoot at each one afterwards. That is why a
-- location is a row of its own: a place name written on each setup could not
-- exist before its first setup. `ShotService` is the only code that writes this
-- table.
--
-- `location_name` is the name the person typed. It is free text and not a link
-- to `planner.shoot_location`, because a plan has one approved place and a
-- shoot can move between several spots inside it.
--
-- `sequence` is the location's place on the list, counted from 1. A new
-- location takes the next number, so it lands below the locations the person
-- already has. The number on the screen ("Location 01") is worked out from
-- this order and is never stored.
--
-- A setup belongs to a location through `planner.shot_setup.shot_location_id`,
-- which is null for a setup with no location. The primary key, the checks, and
-- the foreign key from `planner.shot_setup` are in
-- `R__planner.shot_location.sql`. The foreign key to `planner.plan` is in
-- `R__planner.plan.sql`, next to the key it depends on.

CREATE TABLE IF NOT EXISTS planner.shot_location (
    shot_location_id  UUID                     NOT NULL DEFAULT gen_random_uuid(),
    plan_id           UUID                     NOT NULL,
    sequence          INTEGER                  NOT NULL,
    location_name     TEXT                     NOT NULL,
    created_at        TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
