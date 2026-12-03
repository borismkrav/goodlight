"""Checks the one rule that decides whether two names written by people are the same name.

The shot list, the shoot-day schedule, and the kit list all look a name up
among existing rows through these functions. If the rule drifted, Claude
repeating `the rooftop` would add a second location instead of reusing `Rooftop`.
"""

from pydantic import BaseModel

from backend.schemas.text_comparison import (
    find_item_with_same_name,
    is_same_name,
    list_items_with_same_name,
)


class _NamedRow(BaseModel):
    """A stand-in row whose name is stored in `label`."""

    label: str


def _read_label(row: _NamedRow) -> str:
    """Return the name stored on one stand-in row."""
    return row.label


def test_names_that_differ_only_in_case_punctuation_and_spacing_are_the_same() -> None:
    """`Golden Hour` and `golden  hour!` compare equal."""
    assert is_same_name(first_name="Golden Hour", second_name="golden  hour!")


def test_names_with_different_words_are_not_the_same() -> None:
    """A near match is not a match."""
    assert not is_same_name(first_name="Rooftop", second_name="the rooftop")


def test_find_returns_the_first_row_with_the_same_name() -> None:
    """The first of two rows that match wins, and its own spelling is kept."""
    rows = [_NamedRow(label="Pier"), _NamedRow(label="Skyline."), _NamedRow(label="skyline")]

    found_row = find_item_with_same_name(items=rows, name="SKYLINE", read_name=_read_label)

    assert found_row is rows[1]


def test_find_returns_none_when_the_name_is_new() -> None:
    """None tells the caller to add a row."""
    rows = [_NamedRow(label="Pier")]

    assert find_item_with_same_name(items=rows, name="Beach", read_name=_read_label) is None


def test_list_returns_every_row_with_the_same_name() -> None:
    """Every matching row is returned, in the order given."""
    rows = [_NamedRow(label="Pier"), _NamedRow(label="pier!"), _NamedRow(label="Beach")]

    matching_rows = list_items_with_same_name(items=rows, name="pier", read_name=_read_label)

    assert matching_rows == [rows[0], rows[1]]
