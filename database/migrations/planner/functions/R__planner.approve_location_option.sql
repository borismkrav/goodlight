-- `planner.approve_location_option`: approve one location card and make its
-- place the plan's approved location, in one transaction.
--
-- `PlanService.approve_location_option` calls this through
-- `DbService.call_sp_one_or_none` after `PlanLocationService` checked that the
-- card is a ready, current card of the session. Marking the card approved and
-- storing its place as the plan's location are one call on purpose: when they
-- were two calls, a failure in the second left the card approved and the plan
-- without a location, and the session then refused every retry with "a location
-- was already approved from this session".
--
-- The card is approved only while it is ready, still pending, and no other
-- card of its session is approved, so two approvals that race each other cannot
-- both succeed. The place is then stored through
-- `planner.approve_shoot_location`. Zero rows come back, and nothing is
-- written, when the card no longer qualifies or the plan has no current
-- pairing. This function is `plpgsql` because it reads the card's place and
-- label before it stores them.

DROP FUNCTION IF EXISTS planner.approve_location_option(uuid, text, timestamp with time zone);

CREATE FUNCTION planner.approve_location_option(
    _plan_id            uuid,
    _location_option_id text,
    _approved_at        timestamp with time zone
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE plpgsql
AS $$
DECLARE
    approved_poi_id text;
    approved_label  text;
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM planner.shoot_schedule_location
        WHERE planner.shoot_schedule_location.plan_id = _plan_id
          AND planner.shoot_schedule_location.plan_association = 'current'
    ) THEN
        RETURN;
    END IF;

    UPDATE planner.location_option AS approved_card
    SET selection_status = 'approved'
    WHERE approved_card.location_option_id = _location_option_id
      AND approved_card.plan_id = _plan_id
      AND approved_card.card_state = 'ready'
      AND approved_card.selection_status = 'pending'
      AND NOT EXISTS (
          SELECT 1
          FROM planner.location_option AS session_card
          WHERE session_card.session_id = approved_card.session_id
            AND session_card.selection_status = 'approved'
      )
    RETURNING approved_card.poi_id, approved_card.label
    INTO approved_poi_id, approved_label;
    IF NOT FOUND THEN
        RETURN;
    END IF;

    RETURN QUERY
    SELECT *
    FROM planner.approve_shoot_location(
        _plan_id => _plan_id,
        _poi_id => approved_poi_id,
        _label => approved_label,
        _approved_at => _approved_at
    );
END;
$$;
