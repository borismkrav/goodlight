"""Checks that a float becomes the `Decimal` Postgres needs for a `numeric` stored function argument.

A float is sent as `double precision`, and Postgres then cannot find a
function that declares `numeric`. The mocked-database tests of the services
cannot see that failure, so this rule is pinned here.
"""

from decimal import Decimal

from backend.bin.numeric_parameter import to_numeric_parameter


def test_a_float_keeps_its_written_digits() -> None:
    """1.4 stays 1.4, not 1.399999..."""
    assert to_numeric_parameter(number=1.4) == Decimal("1.4")


def test_a_missing_number_stays_missing() -> None:
    """None passes through, so a nullable column stays null."""
    assert to_numeric_parameter(number=None) is None
