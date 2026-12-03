-- Constraints for `planner.session`.
--
-- The versioned script creates the columns only. The primary key, the indexes,
-- and the foreign keys from `planner.message`, `planner.shoot_schedule`,
-- `planner.gear_proposal`, and `planner.location_option` live here.
-- The foreign keys from this table to `planner.plan` and `planner.person` are
-- in `R__planner.plan.sql` and `R__planner.person.sql`, next to the primary
-- keys they depend on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.
--
-- `fk_message_session`, `fk_shoot_schedule_proposed_in_session`, `fk_gear_proposal_session`,
-- and `fk_location_option_session` point at `pk_session`, and dropping a primary key
-- removes every foreign key that references it. Keeping those foreign keys in
-- this file means one run drops and re-creates them together with the key.
-- Drops go in reverse dependency order and adds in forward order.

ALTER TABLE planner.location_option DROP CONSTRAINT IF EXISTS fk_location_option_session;
ALTER TABLE planner.gear_proposal DROP CONSTRAINT IF EXISTS fk_gear_proposal_session;
ALTER TABLE planner.shoot_schedule DROP CONSTRAINT IF EXISTS fk_shoot_schedule_proposed_in_session;
ALTER TABLE planner.message DROP CONSTRAINT IF EXISTS fk_message_session;
DROP INDEX IF EXISTS planner.ix_session_person_id;
DROP INDEX IF EXISTS planner.ix_session_plan_id;
ALTER TABLE planner.session DROP CONSTRAINT IF EXISTS pk_session;

ALTER TABLE planner.session
    ADD CONSTRAINT pk_session PRIMARY KEY (session_id);

-- A plan's sessions and a person's sessions are each read by owner, oldest first.
CREATE INDEX ix_session_plan_id
    ON planner.session (plan_id, created_at);

CREATE INDEX ix_session_person_id
    ON planner.session (person_id, created_at);

-- Deleting a session deletes its session turns, so removing a plan or a person does
-- not leave orphan messages behind.
ALTER TABLE planner.message
    ADD CONSTRAINT fk_message_session
        FOREIGN KEY (session_id) REFERENCES planner.session (session_id)
        ON DELETE CASCADE;

-- A schedule version that started as a proposal names the session whose card
-- proposed it. The key has no `ON DELETE` action: the version belongs to its
-- plan, and an approved version is part of the plan's history, so deleting a
-- session must not delete it. A plan's session is deleted only with its plan, and
-- `planner.delete_plan` deletes the plan's schedule versions in the same
-- statement, before this key is checked. Deleting a person also deletes their
-- sessions, but `fk_plan_person` blocks deleting a person who still has plans, so
-- no schedule version can point at those sessions.
ALTER TABLE planner.shoot_schedule
    ADD CONSTRAINT fk_shoot_schedule_proposed_in_session
        FOREIGN KEY (proposed_in_session_id) REFERENCES planner.session (session_id);

-- A gear card is shown in one session, so deleting the session deletes its cards.
-- Gear already saved from a card stays in `planner.person_gear`.
ALTER TABLE planner.gear_proposal
    ADD CONSTRAINT fk_gear_proposal_session
        FOREIGN KEY (session_id) REFERENCES planner.session (session_id)
        ON DELETE CASCADE;

-- The location cards are one session's set, so deleting the session deletes them.
ALTER TABLE planner.location_option
    ADD CONSTRAINT fk_location_option_session
        FOREIGN KEY (session_id) REFERENCES planner.session (session_id)
        ON DELETE CASCADE;

COMMENT ON TABLE planner.session IS
    'One session with Claude. Belongs to a person, and to a plan once one is started from it. Owns the message turns that point at it.';
