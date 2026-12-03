-- Create `planner.person_gear`, the gear each person owns.
--
-- One row says that a person owns `quantity` copies of one catalog item.
-- `item_id` points at `gear.item`, the table every camera, lens, and
-- adapter has one row in, so this one table can list any kind of gear
-- behind a real foreign key. `quantity` is required because the app never
-- assumes how many copies of something a person has. `gear_type` is a copy
-- of `gear.item.gear_type` (`camera`, `lens`, or `mount_adapter`). It is
-- stored here so the database can enforce "one default per person and gear
-- type", and the foreign key on `(item_id, gear_type)` keeps the copy equal
-- to the catalog value. `is_default` marks the one item of its type the app
-- uses when nothing else is chosen, such as the camera body a plan starts
-- with. `is_archived` is true after the person archives the item: an
-- archived item stays stored but is treated as not owned, except when the
-- person adds the same item again and the app offers to unarchive it. The
-- primary key, the checks, the unique index, and the foreign keys are in
-- `R__planner.person_gear.sql`, `R__planner.person.sql`, and
-- `R__gear.item.sql`.

CREATE TABLE IF NOT EXISTS planner.person_gear (
    person_id    UUID                     NOT NULL,
    item_id      UUID                     NOT NULL,
    gear_type    VARCHAR(16)              NOT NULL,
    quantity     INTEGER                  NOT NULL,
    is_default   BOOLEAN                  NOT NULL DEFAULT FALSE,
    is_archived  BOOLEAN                  NOT NULL DEFAULT FALSE,
    created_at   TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
