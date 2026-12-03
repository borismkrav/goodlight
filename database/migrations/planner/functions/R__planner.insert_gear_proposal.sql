-- `planner.insert_gear_proposal`: store one gear card shown in a session, and
-- return it.
--
-- `GearService.propose_gear_cards` calls this through `DbService.call_sp_one`
-- once per card when the `save_gear` tool runs. Nothing about the person's
-- gear changes here. Only the card's Save or Unarchive button does, through
-- `planner.resolve_gear_proposal`.
--
-- `_item_id` is null for a product the catalog does not have yet.
-- `_gear_details` is what the card shows. `_card_state` is `save_offered`,
-- `unarchive_offered`, or `already_owned`. `_quantity` is the count the card
-- starts at.
--
-- Argument names start with `_` so a name such as `_session_id` is the
-- argument and `session_id` is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.insert_gear_proposal(
    uuid, text, uuid, jsonb, text, integer, timestamp with time zone
);

CREATE FUNCTION planner.insert_gear_proposal(
    _session_id       uuid,
    _gear_type     text,
    _item_id       uuid,
    _gear_details  jsonb,
    _card_state    text,
    _quantity      integer,
    _created_at    timestamp with time zone
)
RETURNS SETOF planner.gear_proposal
LANGUAGE sql
AS $$
    INSERT INTO planner.gear_proposal (
        session_id,
        gear_type,
        item_id,
        gear_details,
        card_state,
        quantity,
        created_at
    )
    VALUES (
        _session_id,
        _gear_type,
        _item_id,
        _gear_details,
        _card_state,
        _quantity,
        _created_at
    )
    RETURNING *;
$$;
