"""Merge a partial update from the screen onto the row it changes.

An edit request names only the fields the person changed. A field left out
keeps its stored value, and a field sent as `null` is cleared. Pydantic records
which fields the request actually contained (`model_fields_set`), so a field
that was left out can be told apart from one sent as `null`. Shots, setups,
and Shoot Day blocks all follow this rule, so it lives here once.
"""

from pydantic import BaseModel


def merge_sent_fields[StoredRow: BaseModel](
    *, stored_row: StoredRow, partial_update: BaseModel
) -> StoredRow:
    """Return the stored row with every field the request sent replaced by its new value.

    Every field name of `partial_update` must also be a field of `stored_row`.

    Args:
        stored_row: The row as it is stored now.
        partial_update: The request body, which holds only the changed fields.

    Returns:
        A copy of the stored row with the sent fields replaced. The stored row
        itself is not changed.
    """
    sent_values = partial_update.model_dump(exclude_unset=True)
    return stored_row.model_copy(update=sent_values)
