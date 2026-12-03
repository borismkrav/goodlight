-- Constraints for `planner.location_option`.
--
-- The versioned script creates the columns only. The primary key, checks, and
-- unique position live here so a constraint can change by editing this file.
-- The foreign key to `planner.plan` lives in `R__planner.plan.sql` next to that
-- table's primary key. The foreign key to `planner.session` lives in
-- `R__planner.session.sql` for the same reason, and the foreign key to
-- `caches.poi` lives in `R__caches.poi.sql`.

ALTER TABLE planner.location_option DROP CONSTRAINT IF EXISTS ck_location_option_poi_set_when_ready;
ALTER TABLE planner.location_option DROP CONSTRAINT IF EXISTS ck_location_option_selection_status;
ALTER TABLE planner.location_option DROP CONSTRAINT IF EXISTS ck_location_option_card_state;
ALTER TABLE planner.location_option DROP CONSTRAINT IF EXISTS ck_location_option_position_positive;
ALTER TABLE planner.location_option DROP CONSTRAINT IF EXISTS uq_location_option_plan_position;
ALTER TABLE planner.location_option DROP CONSTRAINT IF EXISTS pk_location_option;
DROP INDEX IF EXISTS planner.uq_location_option_plan_position;
DROP INDEX IF EXISTS planner.ix_location_option_plan_place;

ALTER TABLE planner.location_option
    ADD CONSTRAINT pk_location_option PRIMARY KEY (location_option_id);

-- A rejected card stays in the table so a later search can avoid its name.
-- It does not keep the slot, so a replacement card can use the same position.
-- The slot is counted inside one session, so another session starts at position 1.
CREATE UNIQUE INDEX uq_location_option_plan_position
    ON planner.location_option (session_id, position)
    WHERE selection_status IS DISTINCT FROM 'rejected';

ALTER TABLE planner.location_option
    ADD CONSTRAINT ck_location_option_position_positive
        CHECK (position >= 1);

ALTER TABLE planner.location_option
    ADD CONSTRAINT ck_location_option_card_state
        CHECK (card_state IN ('ready', 'unresolved'));

ALTER TABLE planner.location_option
    ADD CONSTRAINT ck_location_option_selection_status
        CHECK (
            selection_status IS NULL
            OR selection_status IN ('pending', 'approved', 'rejected')
        );

-- A ready card always shows a resolved place, and an unresolved slot never
-- does. Without this check a ready card with no `poi_id` would reach the
-- screen with no name, and `planner.location_options` would have nothing to
-- join.
ALTER TABLE planner.location_option
    ADD CONSTRAINT ck_location_option_poi_set_when_ready
        CHECK ((card_state = 'ready') = (poi_id IS NOT NULL));

-- The shared "already shown or rejected" list reads every card of a plan for one
-- scouted-for city and landmark.
CREATE INDEX ix_location_option_plan_place
    ON planner.location_option (plan_id, scouted_for_locality_id, scouted_for_poi_id);

COMMENT ON TABLE planner.location_option IS
    'One location card per plan slot. Rejected rows stay so a replacement search can avoid those names.';
