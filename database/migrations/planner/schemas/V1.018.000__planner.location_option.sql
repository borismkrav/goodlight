-- Create `planner.location_option`, one row per location card on a plan.
--
-- `PlanLocationService` is the only code that writes this table. A ready card
-- (`card_state` `ready`) points at the place it shows through `poi_id`, the
-- `caches.poi` row the place name resolved to, and holds a short label and
-- the bullets that say why the place fits the shoot. The place's name,
-- coordinates, and photo are not copied here: `caches.poi` is the one row
-- that stores them, and the view `planner.location_options` joins them in.
-- An unresolved card (`card_state` `unresolved`) is a slot where no place was
-- confirmed, so it has no `poi_id` and the screen can offer a retry.
-- `position` is the card's slot on the screen. `selection_status` is
-- `pending`, `approved`, or `rejected` on a ready card and null on an
-- unresolved one. Rejected cards stay in the table so their names are sent
-- back to Claude as places not to suggest again;
-- `planner.list_location_options` leaves them off the screen. Constraints
-- live in the repeatable script for this table. The foreign keys to
-- `planner.plan` and `caches.poi` live next to those tables' primary keys.
--
-- `session_id` is the session the card was scouted in. A session holds one set of
-- cards, and a plan can have a set in each of its sessions. `position` is unique
-- inside a session, not inside the whole plan. The foreign key to the session lives
-- next to that table's primary key.
--
-- The four `scouted_for_` columns are the place the plan's schedule named
-- when the card was scouted: the locality (`scouted_for_locality_id`, null
-- only for a schedule with no resolved locality), the borough
-- (`scouted_for_sublocality`) and neighborhood (`scouted_for_neighborhood`),
-- null when the schedule named none, and the landmark (`scouted_for_poi_id`,
-- null for a plan with no landmark). They are not the card's own place. They
-- say which cards fit the plan's current schedule: a card whose scouted-for
-- place no longer matches is outdated and cannot be approved, so cards found
-- in Brooklyn do not stay usable after the schedule moves to Queens. They
-- also scope the "places already shown or rejected" list, which every session of
-- the plan shares. A change that keeps the same place, such as a new time,
-- keeps every card valid. The borough and neighborhood are stored as text
-- because they have no cache row of their own.

CREATE TABLE IF NOT EXISTS planner.location_option (
    location_option_id       VARCHAR(32) NOT NULL,
    plan_id                  UUID        NOT NULL,
    session_id                  UUID        NOT NULL,
    scouted_for_locality_id  VARCHAR(32),
    scouted_for_sublocality  TEXT,
    scouted_for_neighborhood TEXT,
    scouted_for_poi_id       VARCHAR(32),
    poi_id                   VARCHAR(32),
    position                 INTEGER     NOT NULL,
    label                    TEXT,
    match_bullets            JSONB       NOT NULL DEFAULT '[]'::jsonb,
    selection_status         VARCHAR(16),
    card_state               VARCHAR(16) NOT NULL
);
