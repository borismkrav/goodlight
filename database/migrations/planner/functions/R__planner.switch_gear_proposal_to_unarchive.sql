-- `planner.switch_gear_proposal_to_unarchive`: turn a Save card into an
-- Unarchive card, and return it.
--
-- `GearService` calls this when the person presses Save on a card for an
-- item they own but archived. Save would bring the item back without the
-- person seeing that it is an existing item, so nothing is saved and the card
-- offers Unarchive instead. `_item_id` is the catalog item, which a card for a
-- product the catalog lacked did not have yet. `_quantity` is the count
-- stored on the archived item, which Unarchive brings back. Only a card that
-- still offers Save is changed; otherwise no row comes back.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.switch_gear_proposal_to_unarchive(uuid, uuid, integer);

CREATE FUNCTION planner.switch_gear_proposal_to_unarchive(
    _gear_proposal_id  uuid,
    _item_id           uuid,
    _quantity          integer
)
RETURNS SETOF planner.gear_proposal
LANGUAGE sql
AS $$
    UPDATE planner.gear_proposal
    SET card_state = 'unarchive_offered',
        item_id = _item_id,
        quantity = _quantity
    WHERE planner.gear_proposal.gear_proposal_id = _gear_proposal_id
      AND planner.gear_proposal.card_state = 'save_offered'
    RETURNING *;
$$;
