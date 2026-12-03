"""The rule every saved rich-text editor state must pass, shared by notes and descriptions.

A plan's notes and a plan's description are both written in the same Lexical
editor, and both store its saved state as JSON. The check that the state is
usable lives here once, so the two request models cannot drift apart.
"""

import json
from typing import Any


def require_editor_state_within_size(
    *, editor_state: dict[str, Any], max_characters: int
) -> dict[str, Any]:
    """Accept only an object that has a `root` and whose JSON text fits the cap.

    A body without `root` would be stored and then fail to open in the editor,
    leaving text the person cannot read. The size cap matches the database
    check, so an oversized state is a 422 the screen can show and not a
    database error.

    Args:
        editor_state: The editor state as sent.
        max_characters: The longest the state's JSON text may be.

    Returns:
        The same editor state.

    Raises:
        ValueError: The state has no `root`, or its JSON text is longer than
            `max_characters`.
    """
    if "root" not in editor_state:
        raise ValueError("the editor state must have a root")
    serialized_length = len(json.dumps(editor_state))
    if serialized_length > max_characters:
        raise ValueError("the text is too large to save")
    return editor_state
