-- `planner.update_location_option_selection`: set approve or reject on one card.
--
-- The card is updated, then read back from the view
-- `planner.location_options`, so the caller gets the place's name,
-- coordinates, and photo with the new status. The read is a second statement
-- because a `RETURNING` clause can only return the table's own columns. Zero
-- rows come back when the id is unknown or the card is not ready.

DROP FUNCTION IF EXISTS planner.update_location_option_selection(text, text);

CREATE FUNCTION planner.update_location_option_selection(
    _location_option_id text,
    _selection_status   text
)
RETURNS SETOF planner.location_options
LANGUAGE sql
AS $$
    UPDATE planner.location_option
    SET selection_status = _selection_status
    WHERE location_option_id = _location_option_id
      AND card_state = 'ready';

    SELECT *
    FROM planner.location_options
    WHERE location_option_id = _location_option_id
      AND card_state = 'ready';
$$;
