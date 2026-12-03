-- `planner.insert_location_option`: write one location card and return it.
--
-- `PlanLocationService._insert_location_option` calls this after a place passes the
-- city check, or after the attempt budget leaves a slot unresolved.
--
-- The card is stored under the session the caller passes as `_session_id`,
-- stamped with the locality, borough, neighborhood, and landmark
-- (`_scouted_for_locality_id`, `_scouted_for_sublocality`,
-- `_scouted_for_neighborhood`, `_scouted_for_poi_id`) of the schedule it was
-- scouted for. The caller passes them from the plan it loaded, so a card
-- always records the place the search really used. `_poi_id` is the card's own place, the `caches.poi` row
-- its name resolved to, and is null for an unresolved slot. The place's name,
-- coordinates, and photo are not arguments: they are read from that
-- `caches.poi` row.
--
-- The new row is read back from the view `planner.location_options` in a
-- second statement, because a `RETURNING` clause can only return the table's
-- own columns and the caller needs the place's details too.

DROP FUNCTION IF EXISTS planner.insert_location_option(
    text, uuid, integer, text, text, jsonb, text, double precision, double precision, text, text
);

DROP FUNCTION IF EXISTS planner.insert_location_option(
    text, uuid, uuid, integer, text, text, jsonb, text, double precision, double precision, text, text
);

DROP FUNCTION IF EXISTS planner.insert_location_option(
    text, uuid, uuid, text, text, integer, text, text, jsonb, text, double precision, double precision, text, text
);

DROP FUNCTION IF EXISTS planner.insert_location_option(
    text, uuid, uuid, text, text, text, integer, text, jsonb, text, text
);

DROP FUNCTION IF EXISTS planner.insert_location_option(
    text, uuid, uuid, text, text, text, text, text, integer, text, jsonb, text, text
);

CREATE FUNCTION planner.insert_location_option(
    _location_option_id       text,
    _plan_id                  uuid,
    _session_id                  uuid,
    _scouted_for_locality_id  text,
    _scouted_for_sublocality  text,
    _scouted_for_neighborhood text,
    _scouted_for_poi_id       text,
    _poi_id                   text,
    _position                 integer,
    _label                    text,
    _match_bullets            jsonb,
    _selection_status         text,
    _card_state               text
)
RETURNS SETOF planner.location_options
LANGUAGE sql
AS $$
    INSERT INTO planner.location_option (
        location_option_id,
        plan_id,
        session_id,
        scouted_for_locality_id,
        scouted_for_sublocality,
        scouted_for_neighborhood,
        scouted_for_poi_id,
        poi_id,
        position,
        label,
        match_bullets,
        selection_status,
        card_state
    )
    VALUES (
        _location_option_id,
        _plan_id,
        _session_id,
        _scouted_for_locality_id,
        _scouted_for_sublocality,
        _scouted_for_neighborhood,
        _scouted_for_poi_id,
        _poi_id,
        _position,
        _label,
        _match_bullets,
        _selection_status,
        _card_state
    );

    SELECT *
    FROM planner.location_options
    WHERE location_option_id = _location_option_id;
$$;
