"""The one rule for deciding whether two names written by people are the same name.

People write one name in several ways, such as `Sony E` and `sony  e`, or
`Golden Hour` and `golden hour!`. Services that look a name up among existing
rows (gear, shots, setups, locations) compare names through this
module, so the rule is the same everywhere. It remembers nothing between
calls, so these are plain functions. `is_same_name` compares two names, and
`list_items_with_same_name` and `find_item_with_same_name` look through a list
of any kind of row (shots, setups, gear) for the ones that carry a name.
"""

import re
from collections.abc import Callable, Iterable
from typing import TypeVar

ItemT = TypeVar("ItemT")


def normalize_text_for_comparison(text: str) -> str:
    """Return `text` lowercased with punctuation and repeated spaces removed.

    Two spellings of one name, such as `Sony E` and `sony  e`, must compare
    equal. Python compares the normalized text, and the database compares
    `lower(...)`, so both sides agree on what counts as the same name. Use
    the result only to compare names, never to show or store one.

    Args:
        text: A name as the person or Claude wrote it.

    Returns:
        The lowercase text with every run of non-alphanumeric characters
        replaced by one space and the ends trimmed.
    """
    return re.sub(pattern=r"[^a-z0-9]+", repl=" ", string=text.lower()).strip()


def is_same_name(*, first_name: str, second_name: str) -> bool:
    """Say whether two names are the same once case, punctuation, and spacing are ignored.

    This is the one place that decides what "the same name" means, so
    `Rooftop` and `the rooftop!` are judged the same way in every service.

    Args:
        first_name: One name.
        second_name: The name to compare it with.

    Returns:
        True when `normalize_text_for_comparison` gives the same text for both.
    """
    return normalize_text_for_comparison(text=first_name) == normalize_text_for_comparison(
        text=second_name
    )


def list_items_with_same_name(
    *, items: Iterable[ItemT], name: str, read_name: Callable[[ItemT], str]
) -> list[ItemT]:
    """Return every item whose name is the same as `name`, in the order given.

    Each kind of row keeps its name in a different attribute (`location_name`,
    `title`, `setup_name`), so the caller says how to read the name from one
    row. The rule for "the same name" stays in `is_same_name`.

    Args:
        items: The rows to look through, of any one kind.
        name: The name being looked for.
        read_name: Returns the name stored on one row.

    Returns:
        The matching rows, or an empty list when none match.
    """
    return [
        item
        for item in items
        if is_same_name(first_name=read_name(item), second_name=name)
    ]


def find_item_with_same_name(
    *, items: Iterable[ItemT], name: str, read_name: Callable[[ItemT], str]
) -> ItemT | None:
    """Return the first item whose name is the same as `name`.

    Callers use this when a name Claude or the person typed must reuse an
    existing row and not add a second one. Only an exact match after
    normalizing counts: a near match is never guessed, because acting on the
    wrong row is worse than reporting that none was found.

    Args:
        items: The rows to look through, of any one kind.
        name: The name being looked for.
        read_name: Returns the name stored on one row.

    Returns:
        The first matching row, or None when the name is new.
    """
    matching_items = list_items_with_same_name(
        items=items, name=name, read_name=read_name
    )
    if not matching_items:
        return None
    return matching_items[0]
