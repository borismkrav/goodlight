-- Constraints for `planner.gear_proposal`.
--
-- The versioned script creates the columns only. The primary key, the checks,
-- and the index live here so a constraint can change by editing this file.
-- The foreign key to `planner.session` is in `R__planner.session.sql`, and the
-- foreign key to `gear.item` is in `R__gear.item.sql`, each next to the
-- primary key it depends on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.

DROP INDEX IF EXISTS planner.ix_gear_proposal_session_id;
ALTER TABLE planner.gear_proposal DROP CONSTRAINT IF EXISTS ck_gear_proposal_item_known;
ALTER TABLE planner.gear_proposal DROP CONSTRAINT IF EXISTS ck_gear_proposal_resolution;
ALTER TABLE planner.gear_proposal DROP CONSTRAINT IF EXISTS ck_gear_proposal_quantity_positive;
ALTER TABLE planner.gear_proposal DROP CONSTRAINT IF EXISTS ck_gear_proposal_card_state;
ALTER TABLE planner.gear_proposal DROP CONSTRAINT IF EXISTS ck_gear_proposal_gear_type;
ALTER TABLE planner.gear_proposal DROP CONSTRAINT IF EXISTS pk_gear_proposal;

ALTER TABLE planner.gear_proposal
    ADD CONSTRAINT pk_gear_proposal PRIMARY KEY (gear_proposal_id);

ALTER TABLE planner.gear_proposal
    ADD CONSTRAINT ck_gear_proposal_gear_type
        CHECK (gear_type IN ('camera', 'lens', 'mount_adapter'));

ALTER TABLE planner.gear_proposal
    ADD CONSTRAINT ck_gear_proposal_card_state
        CHECK (
            card_state IN (
                'save_offered',
                'saved',
                'unarchive_offered',
                'unarchived',
                'already_owned'
            )
        );

-- A person cannot own zero or a negative number of an item, so the card's
-- count never goes below one.
ALTER TABLE planner.gear_proposal
    ADD CONSTRAINT ck_gear_proposal_quantity_positive
        CHECK (quantity >= 1);

-- `resolved_at` is set exactly when a button was pressed.
ALTER TABLE planner.gear_proposal
    ADD CONSTRAINT ck_gear_proposal_resolution
        CHECK ((card_state IN ('saved', 'unarchived')) = (resolved_at IS NOT NULL));

-- Only a Save card for a product the catalog does not have yet can lack a
-- catalog item. Saving it adds the product and fills `item_id`.
ALTER TABLE planner.gear_proposal
    ADD CONSTRAINT ck_gear_proposal_item_known
        CHECK (item_id IS NOT NULL OR card_state = 'save_offered');

-- A session's cards are read together, oldest first, when the session opens.
CREATE INDEX ix_gear_proposal_session_id
    ON planner.gear_proposal (session_id, created_at);

COMMENT ON TABLE planner.gear_proposal IS
    'A gear card shown in a session. Only its Save or Unarchive button changes the person''s gear.';
