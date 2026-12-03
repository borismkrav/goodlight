-- Create `planner.timeline_entry`, one row per block on a plan's shoot-day schedule.
--
-- A timeline entry (the "schedule item") is the only place a scheduled time is
-- stored. It places one thing on the shoot day: a whole shot setup, a single
-- shot, or a production activity such as arriving or travelling. The creative
-- rows (`planner.shot`, `planner.shot_setup`) hold no start or end time, so a
-- shot stays valid and visible while it is not scheduled. `TimelineService` is
-- the only code that writes this table.
--
-- `start_minute_of_shoot_day` and `end_minute_of_shoot_day` are whole minutes
-- counted from midnight at the start of the plan's shoot date, in the shoot
-- city. 0 is 00:00 on the shoot date, 1020 is 17:00, and 1500 is 01:00 on the
-- next morning. Counting minutes instead of storing a time of day lets a block
-- run past midnight on a night shoot, and a block keeps its place if the person
-- later changes the shoot date. The numbers have no time zone, because the
-- minute counts are read on the shoot city's own clock, so a block never moves
-- when the browser is in another zone. Both are whole minutes, the end is
-- later than the start, and a block ends within two days of the start of the shoot date
-- (the checks are in `R__planner.timeline_entry.sql`). A shot block is 5 minutes
-- long when it is created and the person stretches it one minute at a time, so a
-- block can start and end on any minute.
--
-- `entry_kind` says what the block is:
--   - `shot` is one creative shot, and `shot_id` is set.
--   - `shot_setup` is a whole creative setup, and `shot_setup_id` is set. Its
--     times are not chosen on their own: while it is `accepted` it is exactly
--     the span of its shots' blocks (see below).
--   - `arrive`, `lighting_setup`, `travel`, `break`, `packup`, and `other` are
--     production activities. They have a `title`, and neither creative id.
-- `lighting_setup` is rigging the lights, and is named apart from `shot_setup`,
-- which is the creative collection of shots.
--
-- A `shot_setup` block and the `shot` blocks of the shots in that setup are one
-- unit. Every accepted shot of an `accepted` setup block has a `shot` block in
-- the setup block's span, and the setup block starts where the earliest of those
-- blocks starts and ends where the latest ends. So the setup block grows when
-- the person stretches a shot, shrinks when a shot is shortened or removed, and
-- moves when the person moves it (the screen moves the shots with it). A setup
-- with no shots keeps the times it was given. The rule is kept by
-- `planner.fit_setup_blocks_to_shot_blocks` (after every time change) and
-- `planner.sync_setup_blocks_with_shots` (after every change to the shot list),
-- both of which are plain stored functions in the repeatable scripts.
--
-- The row a block is drawn in on the Shoot Day chart is not stored. It is worked
-- out from the creative data: a `shot_setup` block sits in its setup's location
-- (`planner.shot_setup.shot_location_id`), a `shot` block sits in its setup's
-- location, and an activity sits in the "Production" row. So a block changes row
-- when the person changes the setup's location on the Shots tab, and there is no
-- second copy of the location to keep in step.
--
-- `is_locked` marks a block whose time must not be moved by a ripple. A locked
-- block is an anchor that shifting later shots stops at.
--
-- `title` is the name of an activity. A `shot` or `shot_setup` block is null
-- here because it shows the live name of the shot or setup it points at.
--
-- `timeline_status` is `suggested` (Claude proposed it and the person has not
-- answered), `accepted` (it is on the shoot day), or `removed` (the person
-- unscheduled it). A removed row stays stored so Claude does not suggest the
-- same block again. Removing a block never deletes the shot or setup. The
-- primary key and the checks are in `R__planner.timeline_entry.sql`. The foreign
-- keys to `planner.plan`, `planner.shot`, and `planner.shot_setup` are in the
-- repeatable scripts of those tables, next to the keys they depend on.

CREATE TABLE IF NOT EXISTS planner.timeline_entry (
    timeline_entry_id         UUID                     NOT NULL DEFAULT gen_random_uuid(),
    plan_id                   UUID                     NOT NULL,
    start_minute_of_shoot_day INTEGER                  NOT NULL,
    end_minute_of_shoot_day   INTEGER                  NOT NULL,
    title                     TEXT                     NULL,
    entry_kind                VARCHAR(16)              NOT NULL DEFAULT 'other',
    shot_id                   UUID                     NULL,
    shot_setup_id             UUID                     NULL,
    is_locked                 BOOLEAN                  NOT NULL DEFAULT FALSE,
    timeline_status           VARCHAR(16)              NOT NULL DEFAULT 'suggested',
    created_at                TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
