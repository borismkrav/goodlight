-- Constraints for `planner.plan_participant`.
--
-- The versioned script creates the columns only. The primary key, the unique
-- key, the checks, and the index live here. The foreign key to `planner.plan`
-- is in `R__planner.plan.sql` and the foreign key to `planner.participant` is
-- in `R__planner.participant.sql`, next to the primary keys they depend on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.

DROP INDEX IF EXISTS planner.ix_plan_participant_participant_id;
-- `ix_plan_participant_plan_id` was an earlier index on `plan_id` alone; the
-- unique key covers it, so it is dropped and not created again.
DROP INDEX IF EXISTS planner.ix_plan_participant_plan_id;
ALTER TABLE planner.plan_participant DROP CONSTRAINT IF EXISTS ck_plan_participant_plan_role;
ALTER TABLE planner.plan_participant DROP CONSTRAINT IF EXISTS uq_plan_participant_plan_participant;
ALTER TABLE planner.plan_participant DROP CONSTRAINT IF EXISTS pk_plan_participant;

ALTER TABLE planner.plan_participant
    ADD CONSTRAINT pk_plan_participant PRIMARY KEY (plan_participant_id);

-- A participant is on a plan at most once, with one role. The API raises a
-- clear error when this key refuses an insert.
ALTER TABLE planner.plan_participant
    ADD CONSTRAINT uq_plan_participant_plan_participant UNIQUE (plan_id, participant_id);

-- A role is required: not empty, not padded with spaces, and at most 100
-- characters. The API trims the role and enforces the same cap on
-- `AddPlanParticipantEntry` and `PlanRoleEntry`, so a blank, padded, or longer
-- value means a caller skipped the API. Every length limit on the participant
-- tables is a check like this one, and the columns are plain `TEXT`.
ALTER TABLE planner.plan_participant
    ADD CONSTRAINT ck_plan_participant_plan_role
        CHECK (
            plan_role <> ''
            AND plan_role = btrim(plan_role)
            AND char_length(plan_role) <= 100
        );

-- The unique key above already finds the people on one plan, because `plan_id`
-- is its first column, so `plan_id` needs no index of its own. `participant_id`
-- is the second column, so this index serves what starts from a contact:
-- `plan_count` in `planner.participants` and the delete cascade from
-- `fk_plan_participant_participant`.
CREATE INDEX ix_plan_participant_participant_id ON planner.plan_participant (participant_id);

COMMENT ON TABLE planner.plan_participant IS
    'One participant on one plan, with the role they have on that shoot. A participant is on a plan at most once.';
