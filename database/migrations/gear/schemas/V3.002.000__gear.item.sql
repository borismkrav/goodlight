-- Create `gear.item`, one row per piece of catalog gear of any kind.
--
-- Cameras, lenses, and adapters have different columns, so each has its own
-- table. This table gives all of them one shared id and says which table
-- holds the details. `planner.person_gear` points at `item_id` and
-- `gear_type` together, so one real foreign key can list any kind of gear a
-- person owns and the gear type copied there stays correct. `gear_type` is
-- `camera`, `lens`, or `mount_adapter`. The detail tables use the same
-- `item_id` as their primary key. The checks and the foreign keys are in
-- `R__gear.item.sql`.

CREATE TABLE IF NOT EXISTS gear.item (
    item_id     UUID                     NOT NULL DEFAULT gen_random_uuid(),
    gear_type   VARCHAR(16)              NOT NULL,
    created_at  TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
