-- `planner.insert_plan`: write a new plan and return it.
--
-- `PlanService._insert_started_plan_row` calls this through
-- `DbService.call_sp_one`, which issues `SELECT * FROM
-- planner.insert_plan(_person_id => ..., _created_at => ..., ...)`. Named
-- arguments mean the Python call does not depend on parameter order.
-- `_person_id` is the person the plan belongs to, and also the owner of the
-- plan's first session.
--
-- One call inserts everything a new plan needs, so a crash cannot leave a
-- plan without its pieces:
--
-- - the `planner.plan` row, at stage `shoot_schedule`;
-- - its first session in `planner.session`, so the plan always has
--   a session to write to. The session turns are stored later in
--   `planner.message`. When `_session_id` is null, a new session
--   named `Shoot Schedule` is inserted. When it names a session the person
--   already had with no plan, that session becomes the plan's first
--   session instead (its `plan_id` is set), keeps its name and its
--   turns, and no second session is created. This is how a plan
--   started from a general session continues in that same session. The update
--   matches only a session that belongs to `_person_id` and has no plan
--   yet, and raises when none matches, so a plan can never take over
--   another person's session or a session that already has a plan;
-- - its first `planner.shoot_schedule` row, status `started`, which holds the
--   schedule once extraction runs;
-- - its first `planner.shoot_schedule_location` row, `current`, with no
--   location yet.
--
-- The returned row is `planner.plans_with_current_pairing`, shaped like the
-- `Plan` model. `plan_id` is not an argument. The column default
-- `gen_random_uuid()` generates it, and the returned row carries it.
-- `plan_name` is not an argument. The column default `Untitled` fills it on
-- insert, and a later `planner.update_plan` replaces it when Claude returns a
-- title.
--
-- This function is `plpgsql`, not `sql`, because it needs the ids it just
-- generated to insert the next row. Argument names start with `_` so a bare
-- name such as `plan_id` is the column, not the argument.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script, so the
-- function body here is always the one in the database. To change the
-- function, edit this file. The DROP lines come first because
-- `CREATE OR REPLACE` cannot change the argument list or the return type.

DROP FUNCTION IF EXISTS planner.insert_plan(
    uuid, timestamp with time zone, text, text, integer, integer, jsonb, text, jsonb, text, text, integer, boolean
);

DROP FUNCTION IF EXISTS planner.insert_plan(
    uuid, timestamp with time zone, text
);

DROP FUNCTION IF EXISTS planner.insert_plan(
    uuid, timestamp with time zone, text, uuid
);

CREATE FUNCTION planner.insert_plan(
    _person_id       uuid,
    _created_at      timestamp with time zone,
    _user_request    text,
    _session_id uuid
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE plpgsql
AS $$
DECLARE
    inserted_plan_id     uuid;
    inserted_schedule_id uuid;
BEGIN
    INSERT INTO planner.plan (
        person_id,
        created_at,
        user_request,
        plan_status
    )
    VALUES (
        _person_id,
        _created_at,
        _user_request,
        'shoot_schedule'
    )
    RETURNING planner.plan.plan_id INTO inserted_plan_id;

    IF _session_id IS NULL THEN
        INSERT INTO planner.session (
            person_id,
            plan_id,
            session_name,
            created_at
        )
        VALUES (
            _person_id,
            inserted_plan_id,
            'Shoot Schedule',
            _created_at
        );
    ELSE
        UPDATE planner.session
        SET plan_id = inserted_plan_id
        WHERE planner.session.session_id = _session_id
            AND planner.session.person_id = _person_id
            AND planner.session.plan_id IS NULL;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Session % is not a plan-less session of person %',
                _session_id, _person_id
                USING ERRCODE = '22023';
        END IF;
    END IF;

    INSERT INTO planner.shoot_schedule (
        plan_id,
        shoot_schedule_status,
        created_at
    )
    VALUES (
        inserted_plan_id,
        'started',
        _created_at
    )
    RETURNING planner.shoot_schedule.shoot_schedule_id INTO inserted_schedule_id;

    INSERT INTO planner.shoot_schedule_location (
        plan_id,
        shoot_schedule_id,
        plan_association,
        created_at
    )
    VALUES (
        inserted_plan_id,
        inserted_schedule_id,
        'current',
        _created_at
    );

    RETURN QUERY
    SELECT *
    FROM planner.plans_with_current_pairing
    WHERE planner.plans_with_current_pairing.plan_id = inserted_plan_id;
END;
$$;
