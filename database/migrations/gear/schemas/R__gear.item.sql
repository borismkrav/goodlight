-- Constraints for `gear.item`.
--
-- The versioned script creates the columns only. The primary key, the
-- unique `(item_id, gear_type)` pair, and the check live here, together with
-- the foreign keys that point at this table from `gear.camera`, `gear.lens`,
-- `gear.mount_adapter`, `planner.person_gear`, `planner.gear_proposal`, and
-- `planner.plan_gear`.
-- Dropping `pk_item` or `uq_item_id_gear_type` removes those keys, so they
-- are dropped and added again in this file.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE planner.plan_gear DROP CONSTRAINT IF EXISTS fk_plan_gear_item;
ALTER TABLE planner.gear_proposal DROP CONSTRAINT IF EXISTS fk_gear_proposal_item;
ALTER TABLE planner.person_gear DROP CONSTRAINT IF EXISTS fk_person_gear_item;
ALTER TABLE gear.mount_adapter DROP CONSTRAINT IF EXISTS fk_mount_adapter_item;
ALTER TABLE gear.lens DROP CONSTRAINT IF EXISTS fk_lens_item;
ALTER TABLE gear.camera DROP CONSTRAINT IF EXISTS fk_camera_item;
ALTER TABLE gear.item DROP CONSTRAINT IF EXISTS ck_item_gear_type;
ALTER TABLE gear.item DROP CONSTRAINT IF EXISTS uq_item_id_gear_type;
ALTER TABLE gear.item DROP CONSTRAINT IF EXISTS pk_item;

ALTER TABLE gear.item
    ADD CONSTRAINT pk_item PRIMARY KEY (item_id);

-- `item_id` alone is already unique. The pair is declared unique as well
-- because a foreign key can only point at columns with a unique constraint,
-- and `fk_person_gear_item` and `fk_gear_proposal_item` below point at the
-- pair.
ALTER TABLE gear.item
    ADD CONSTRAINT uq_item_id_gear_type UNIQUE (item_id, gear_type);

-- Lights and modifiers are added to this list when their tables exist.
ALTER TABLE gear.item
    ADD CONSTRAINT ck_item_gear_type
        CHECK (gear_type IN ('camera', 'lens', 'mount_adapter'));

ALTER TABLE gear.camera
    ADD CONSTRAINT fk_camera_item
        FOREIGN KEY (item_id) REFERENCES gear.item (item_id);

ALTER TABLE gear.lens
    ADD CONSTRAINT fk_lens_item
        FOREIGN KEY (item_id) REFERENCES gear.item (item_id);

ALTER TABLE gear.mount_adapter
    ADD CONSTRAINT fk_mount_adapter_item
        FOREIGN KEY (item_id) REFERENCES gear.item (item_id);

-- The key covers `gear_type` as well as `item_id`, so the copy of the gear
-- type on `planner.person_gear` can never disagree with the catalog. That
-- copy is what `uq_person_gear_default_per_gear_type` groups by.
ALTER TABLE planner.person_gear
    ADD CONSTRAINT fk_person_gear_item
        FOREIGN KEY (item_id, gear_type) REFERENCES gear.item (item_id, gear_type);

-- A gear card points at the catalog item it offers, with the same gear type.
-- A null `item_id` (a product not in the catalog yet) is not checked.
ALTER TABLE planner.gear_proposal
    ADD CONSTRAINT fk_gear_proposal_item
        FOREIGN KEY (item_id, gear_type) REFERENCES gear.item (item_id, gear_type);

-- A plan's gear row points at the catalog item with the same gear type. A
-- null `item_id` (an item not in the catalog) is not checked.
ALTER TABLE planner.plan_gear
    ADD CONSTRAINT fk_plan_gear_item
        FOREIGN KEY (item_id, gear_type) REFERENCES gear.item (item_id, gear_type);

COMMENT ON TABLE gear.item IS
    'One row per piece of catalog gear. The detail table named by gear_type has the same item_id.';
