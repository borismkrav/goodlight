-- Constraints for `planner.plan_gear`.
--
-- The versioned script creates the columns only. The primary key, the
-- checks, and the unique index live here. The foreign key to `planner.plan`
-- is in `R__planner.plan.sql` and the foreign key to `gear.item` is in
-- `R__gear.item.sql`, next to the keys they depend on.
--
-- `fk_shot_plan_gear_plan_gear` points at `pk_plan_gear`, and dropping a
-- primary key removes every foreign key that references it. Keeping that
-- foreign key in this file means one run drops and re-creates it with the
-- primary key. If it lived in `R__planner.shot_plan_gear.sql`, an edit here
-- would remove it and Flyway would not re-run that other file.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.

ALTER TABLE planner.shot_plan_gear DROP CONSTRAINT IF EXISTS fk_shot_plan_gear_plan_gear;
DROP INDEX IF EXISTS planner.uq_plan_gear_item_per_source;
DROP INDEX IF EXISTS planner.ix_plan_gear_plan_id;
ALTER TABLE planner.plan_gear DROP CONSTRAINT IF EXISTS ck_plan_gear_rental_cost_non_negative;
ALTER TABLE planner.plan_gear DROP CONSTRAINT IF EXISTS ck_plan_gear_rental_only_when_rented;
ALTER TABLE planner.plan_gear DROP CONSTRAINT IF EXISTS ck_plan_gear_rental_cost_has_currency;
ALTER TABLE planner.plan_gear DROP CONSTRAINT IF EXISTS ck_plan_gear_owned_is_catalog_item;
ALTER TABLE planner.plan_gear DROP CONSTRAINT IF EXISTS ck_plan_gear_status;
ALTER TABLE planner.plan_gear DROP CONSTRAINT IF EXISTS ck_plan_gear_source;
ALTER TABLE planner.plan_gear DROP CONSTRAINT IF EXISTS ck_plan_gear_gear_type;
ALTER TABLE planner.plan_gear DROP CONSTRAINT IF EXISTS pk_plan_gear;

ALTER TABLE planner.plan_gear
    ADD CONSTRAINT pk_plan_gear PRIMARY KEY (plan_gear_id);

-- A kit item that is planned for a shot lists that shot in
-- `planner.shot_plan_gear`. Deleting the kit row deletes those links.
ALTER TABLE planner.shot_plan_gear
    ADD CONSTRAINT fk_shot_plan_gear_plan_gear
        FOREIGN KEY (plan_gear_id) REFERENCES planner.plan_gear (plan_gear_id)
        ON DELETE CASCADE;

-- `other` is for an item with no catalog table, such as a tripod or a
-- reflector. Postgres rejects any other value.
ALTER TABLE planner.plan_gear
    ADD CONSTRAINT ck_plan_gear_gear_type
        CHECK (gear_type IN ('camera', 'lens', 'mount_adapter', 'other'));

ALTER TABLE planner.plan_gear
    ADD CONSTRAINT ck_plan_gear_source
        CHECK (gear_source IN ('owned', 'rented', 'borrowed'));

ALTER TABLE planner.plan_gear
    ADD CONSTRAINT ck_plan_gear_status
        CHECK (plan_gear_status IN ('suggested', 'accepted', 'removed'));

-- An owned row stands for an item in the person's inventory, and the
-- inventory only holds catalog items, so an owned row needs an `item_id`.
ALTER TABLE planner.plan_gear
    ADD CONSTRAINT ck_plan_gear_owned_is_catalog_item
        CHECK (gear_source <> 'owned' OR item_id IS NOT NULL);

-- A price without a currency, or a currency without a price, cannot be shown.
ALTER TABLE planner.plan_gear
    ADD CONSTRAINT ck_plan_gear_rental_cost_has_currency
        CHECK ((rental_cost IS NULL) = (rental_currency IS NULL));

-- Only a rented item costs anything to rent.
ALTER TABLE planner.plan_gear
    ADD CONSTRAINT ck_plan_gear_rental_only_when_rented
        CHECK (gear_source = 'rented' OR rental_cost IS NULL);

ALTER TABLE planner.plan_gear
    ADD CONSTRAINT ck_plan_gear_rental_cost_non_negative
        CHECK (rental_cost IS NULL OR rental_cost >= 0);

CREATE INDEX ix_plan_gear_plan_id ON planner.plan_gear (plan_id);

-- The same catalog item from the same source is listed once per plan, so
-- Claude suggesting the lens twice does not make two rows. A removed row is
-- left out, so the person can add an item back after removing it. An item
-- with no `item_id` is not limited, because two free-text items can share a
-- name.
CREATE UNIQUE INDEX uq_plan_gear_item_per_source
    ON planner.plan_gear (plan_id, item_id, gear_source)
    WHERE item_id IS NOT NULL AND plan_gear_status <> 'removed';

COMMENT ON TABLE planner.plan_gear IS
    'The gear a plan uses: one row per item, owned, rented, or borrowed, with a status of suggested, accepted, or removed.';
