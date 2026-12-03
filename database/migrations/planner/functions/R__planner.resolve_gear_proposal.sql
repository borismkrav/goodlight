-- `planner.resolve_gear_proposal`: record that a gear card's button was
-- pressed, and return the card.
--
-- `GearService` calls this after it changed `planner.person_gear` for the
-- card. `_card_state` is `saved` or `unarchived`. The row is only updated
-- while it still offers that button: a Save card is `save_offered` and an
-- Unarchive card is `unarchive_offered`. A card that was already pressed, or
-- that offers the other button, is left as it is and no row comes back, so
-- pressing a button twice cannot change the card twice. `_item_id` is the
-- catalog item the card ended up with, which is new when Save added a
-- product to the catalog. `_quantity` is the count the person chose.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.resolve_gear_proposal(
    uuid, text, uuid, integer, timestamp with time zone
);

CREATE FUNCTION planner.resolve_gear_proposal(
    _gear_proposal_id  uuid,
    _card_state        text,
    _item_id           uuid,
    _quantity          integer,
    _resolved_at       timestamp with time zone
)
RETURNS SETOF planner.gear_proposal
LANGUAGE sql
AS $$
    UPDATE planner.gear_proposal
    SET card_state = _card_state,
        item_id = _item_id,
        quantity = _quantity,
        resolved_at = _resolved_at
    WHERE planner.gear_proposal.gear_proposal_id = _gear_proposal_id
      AND planner.gear_proposal.card_state = CASE _card_state
          WHEN 'saved' THEN 'save_offered'
          WHEN 'unarchived' THEN 'unarchive_offered'
      END
    RETURNING *;
$$;
