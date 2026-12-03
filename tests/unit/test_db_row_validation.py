"""Checks that stored-procedure rows are counted and validated before use.

These tests call `DbService._validate_rows` with dictionaries. They do not
open Postgres. A caller that skips this helper would hand a column
dictionary to the rest of the app, or treat zero rows as one plan.
"""

import pytest
from pydantic import BaseModel, ValidationError

from backend.bin.db_service import DbService, UnexpectedRowCount


class NameRow(BaseModel):
    """One name column, used to check validation without a real table."""

    name: str


def test_one_row_returns_the_model() -> None:
    """Exactly one matching row becomes the model."""
    stored_row = DbService._validate_rows(
        sp_name="planner.get_plan",
        rows=[{"name": "Miami"}],
        row_model=NameRow,
        allowed_count="one",
    )

    assert stored_row == NameRow(name="Miami")


def test_one_row_rejects_an_empty_result() -> None:
    """A call that requires one row fails when the function returns nothing."""
    with pytest.raises(UnexpectedRowCount) as raised:
        DbService._validate_rows(
            sp_name="planner.get_plan",
            rows=[],
            row_model=NameRow,
            allowed_count="one",
        )

    assert raised.value.sp_name == "planner.get_plan"
    assert raised.value.allowed_count == "one"
    assert raised.value.actual_count == 0


def test_one_row_rejects_more_than_one_row() -> None:
    """A call that requires one row fails when the function returns two."""
    with pytest.raises(UnexpectedRowCount) as raised:
        DbService._validate_rows(
            sp_name="planner.insert_plan",
            rows=[{"name": "Miami"}, {"name": "Lisbon"}],
            row_model=NameRow,
            allowed_count="one",
        )

    assert raised.value.allowed_count == "one"
    assert raised.value.actual_count == 2


def test_one_or_none_returns_none_when_the_function_returns_nothing() -> None:
    """A lookup that may miss returns None for an empty result."""
    stored_row = DbService._validate_rows(
        sp_name="caches.get_locality",
        rows=[],
        row_model=NameRow,
        allowed_count="one_or_none",
    )

    assert stored_row is None


def test_one_or_none_rejects_more_than_one_row() -> None:
    """A lookup that identifies one record fails when two rows come back."""
    with pytest.raises(UnexpectedRowCount) as raised:
        DbService._validate_rows(
            sp_name="caches.get_locality",
            rows=[{"name": "Miami"}, {"name": "Lisbon"}],
            row_model=NameRow,
            allowed_count="one_or_none",
        )

    assert raised.value.allowed_count == "one_or_none"
    assert raised.value.actual_count == 2


def test_many_rows_returns_a_list_of_models() -> None:
    """Every returned row is validated, and the order is kept."""
    stored_rows = DbService._validate_rows(
        sp_name="planner.list_plans",
        rows=[{"name": "Miami"}, {"name": "Lisbon"}],
        row_model=NameRow,
        allowed_count="many",
    )

    assert stored_rows == [NameRow(name="Miami"), NameRow(name="Lisbon")]


def test_many_rows_allows_an_empty_list() -> None:
    """A list call treats no rows as an empty list."""
    stored_rows = DbService._validate_rows(
        sp_name="planner.list_plans",
        rows=[],
        row_model=NameRow,
        allowed_count="many",
    )

    assert stored_rows == []


def test_a_row_that_does_not_match_the_model_raises_validation_error() -> None:
    """A missing column fails validation instead of returning a dictionary."""
    with pytest.raises(ValidationError):
        DbService._validate_rows(
            sp_name="planner.get_plan",
            rows=[{}],
            row_model=NameRow,
            allowed_count="one",
        )
