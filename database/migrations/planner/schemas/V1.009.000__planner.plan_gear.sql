-- Create `planner.plan_gear`, the gear a plan uses.
--
-- One row says that one item is on one plan's kit list. The item can be one
-- the person owns, one they rent, or one they borrow. A person's own
-- inventory is `planner.person_gear`; this table is separate so that a lens
-- rented for one shoot never becomes a permanent item of theirs.
--
-- `item_id` points at `gear.item` when the item is in the catalog, and is
-- null for an item that is not (a rented softbox, for example). `gear_type`
-- is `camera`, `lens`, `mount_adapter`, or `other`. It is stored on the row,
-- and not read from the catalog, so a free-text item still has a type. For a
-- catalog item the foreign key on `(item_id, gear_type)` keeps it equal to
-- the catalog value. `display_name` is the name the plan shows. It is
-- copied when the row is written, so an old plan keeps the name it had when
-- the person planned it, even if the catalog row is later renamed or the
-- person archives the item from their inventory.
--
-- `gear_source` says where the item comes from: `owned`, `rented`, or
-- `borrowed`. `rental_cost` and `rental_currency` (a three-letter code such
-- as `USD`) are filled only for a rented item, and only together.
--
-- `plan_gear_status` is `suggested` (Claude proposed it and the person has
-- not answered), `accepted` (it is on the kit list), or `removed` (the person
-- dropped it). A removed row stays stored so Claude does not suggest the same
-- item again. The primary key, the checks, and the unique index are in
-- `R__planner.plan_gear.sql`. The foreign key to `planner.plan` is in
-- `R__planner.plan.sql`, and the foreign key to `gear.item` is in
-- `R__gear.item.sql`, next to the keys they depend on.

CREATE TABLE IF NOT EXISTS planner.plan_gear (
    plan_gear_id     UUID                     NOT NULL DEFAULT gen_random_uuid(),
    plan_id          UUID                     NOT NULL,
    item_id          UUID                     NULL,
    gear_type        VARCHAR(16)              NOT NULL,
    display_name     TEXT                     NOT NULL,
    gear_source      VARCHAR(16)              NOT NULL,
    rental_cost      NUMERIC(10, 2)           NULL,
    rental_currency  VARCHAR(3)               NULL,
    plan_gear_status VARCHAR(16)              NOT NULL DEFAULT 'suggested',
    created_at       TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
