-- Create `gear.mount_adapter`, the details of each lens mount adapter.
--
-- An adapter sits between a lens and a body that use different mounts, for
-- example a Canon EF lens on a Sony E body. `from_mount_id` is the mount of
-- the lens side and `to_mount_id` is the mount of the body side. `maker` and
-- `model` name the product and can be null when a person only says "an EF to
-- E adapter". `focal_multiplier` is 1 for a plain adapter and below 1 for
-- an adapter with optics that widens the view, such as a speed booster.
-- `keeps_autofocus` is true when autofocus still works through the adapter,
-- false when it does not, and null when it is not known. `item_id`,
-- `record_status`, and `record_source` mean the same as on `gear.camera`.
-- The primary key, the unique adapter, the checks, and the foreign keys are
-- in `R__gear.mount_adapter.sql`, `R__gear.item.sql`, and
-- `R__gear.mount.sql`.

CREATE TABLE IF NOT EXISTS gear.mount_adapter (
    item_id           UUID           NOT NULL,
    maker             TEXT,
    model             TEXT,
    from_mount_id     UUID           NOT NULL,
    to_mount_id       UUID           NOT NULL,
    focal_multiplier  NUMERIC(4, 2)  NOT NULL DEFAULT 1,
    keeps_autofocus   BOOLEAN,
    record_status     VARCHAR(16)    NOT NULL DEFAULT 'pending',
    record_source     VARCHAR(16)    NOT NULL
);
