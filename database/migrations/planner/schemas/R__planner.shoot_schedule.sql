-- Constraints for `planner.shoot_schedule`.
--
-- The versioned script creates the columns only. The primary key, the checks,
-- the index, and the self reference live here so a constraint can change by
-- editing this file. The foreign keys to `planner.plan` and `planner.session` live
-- in `R__planner.plan.sql` and `R__planner.session.sql`, next to the primary keys
-- they point at. The foreign key from `planner.shoot_schedule_location` lives
-- here, next to the primary key it points at.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Foreign
-- keys are dropped before the primary key and added after it.

ALTER TABLE planner.shoot_schedule_location DROP CONSTRAINT IF EXISTS fk_shoot_schedule_location_shoot_schedule;
ALTER TABLE planner.shoot_schedule DROP CONSTRAINT IF EXISTS fk_shoot_schedule_based_on;
DROP INDEX IF EXISTS planner.ix_shoot_schedule_proposed_in_session_id;
DROP INDEX IF EXISTS planner.ix_shoot_schedule_plan_id;
ALTER TABLE planner.shoot_schedule DROP CONSTRAINT IF EXISTS ck_shoot_schedule_next_day_start;
ALTER TABLE planner.shoot_schedule DROP CONSTRAINT IF EXISTS ck_shoot_schedule_sun_window;
ALTER TABLE planner.shoot_schedule DROP CONSTRAINT IF EXISTS ck_shoot_schedule_proposal_place;
ALTER TABLE planner.shoot_schedule DROP CONSTRAINT IF EXISTS ck_shoot_schedule_status;
ALTER TABLE planner.shoot_schedule DROP CONSTRAINT IF EXISTS pk_shoot_schedule;

ALTER TABLE planner.shoot_schedule
    ADD CONSTRAINT pk_shoot_schedule PRIMARY KEY (shoot_schedule_id);

-- `started` is the insert before extraction. `gathering_schedule` accepts a
-- reply while a schedule group is empty. `schedule_collected` means every
-- group is stored and the user has not confirmed. `proposed` is a proposal
-- card waiting for Approve. `confirmed` is the user's confirmation or
-- approval. `rejected` is a version that was never confirmed and was replaced
-- by a restore. `failed` is a version whose extraction stopped. Postgres
-- rejects any other value.
ALTER TABLE planner.shoot_schedule
    ADD CONSTRAINT ck_shoot_schedule_status
        CHECK (shoot_schedule_status IN (
            'started',
            'gathering_schedule',
            'schedule_collected',
            'proposed',
            'confirmed',
            'rejected',
            'failed'
        ));

-- A proposal names the session that shows its card and a resolved locality,
-- because the place is looked up before the card is shown and a proposal whose
-- place was not found is refused. A version made by extraction has neither
-- until extraction fills the locality, so the rule applies to `proposed` rows
-- only.
ALTER TABLE planner.shoot_schedule
    ADD CONSTRAINT ck_shoot_schedule_proposal_place
        CHECK (
            shoot_schedule_status <> 'proposed'
            OR (proposed_in_session_id IS NOT NULL AND locality_id IS NOT NULL)
        );

-- A start on the next day needs a start time and a date to count from, or
-- the marker would move nothing.
ALTER TABLE planner.shoot_schedule
    ADD CONSTRAINT ck_shoot_schedule_next_day_start
        CHECK (
            NOT window_starts_next_day
            OR (window_start_local IS NOT NULL AND shoot_date IS NOT NULL)
        );

-- A sun window is one object in the application, so its four columns are
-- all set or all null. A half-stored window, such as an event with no
-- offsets, or an end offset with no point to count it from, could not be
-- turned into clock times. An end offset point of `clock_time` means the end
-- is the stored `window_end_local`. `golden_hour` and `blue_hour` are the
-- events for a user who did not say morning or evening, and have no time until
-- they do.
-- The event names are the `SunWindowEventKind` values in
-- `backend/schemas/sun_models.py`.
ALTER TABLE planner.shoot_schedule
    ADD CONSTRAINT ck_shoot_schedule_sun_window
        CHECK (
            (
                sun_window_event IS NULL
                AND sun_window_start_offset_minutes IS NULL
                AND sun_window_end_offset_minutes IS NULL
                AND sun_window_end_offset_from IS NULL
            )
            OR (
                sun_window_event IN (
                    'sunrise',
                    'sunset',
                    'morning_golden_hour',
                    'evening_golden_hour',
                    'morning_blue_hour',
                    'evening_blue_hour',
                    'golden_hour',
                    'blue_hour'
                )
                AND sun_window_start_offset_minutes IS NOT NULL
                AND sun_window_end_offset_minutes IS NOT NULL
                AND sun_window_end_offset_from IN ('event_end', 'shoot_start', 'clock_time')
            )
        );

-- A session's proposal cards are read together, oldest first, when the session
-- opens.
CREATE INDEX ix_shoot_schedule_proposed_in_session_id
    ON planner.shoot_schedule (proposed_in_session_id, created_at);

-- Deleting a plan deletes its schedule versions by `plan_id`. Without this
-- index that delete scans the whole table.
CREATE INDEX ix_shoot_schedule_plan_id
    ON planner.shoot_schedule (plan_id);

ALTER TABLE planner.shoot_schedule
    ADD CONSTRAINT fk_shoot_schedule_based_on
        FOREIGN KEY (based_on_shoot_schedule_id) REFERENCES planner.shoot_schedule (shoot_schedule_id);

ALTER TABLE planner.shoot_schedule_location
    ADD CONSTRAINT fk_shoot_schedule_location_shoot_schedule
        FOREIGN KEY (shoot_schedule_id) REFERENCES planner.shoot_schedule (shoot_schedule_id);

COMMENT ON TABLE planner.shoot_schedule IS
    'One version of a plan''s shoot schedule, made by extraction or proposed in a session. An edit adds a row, so earlier versions stay as history.';
