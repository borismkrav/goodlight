"""Checks `parse_coordinate_pair`, which tells a typed point from a typed place name.

The Set location box sends every query through it. A wrong answer either
hides a real coordinate pair from the person, or turns a street address such
as "100 20000" into a point in the ocean.
"""

import pytest

from backend.place.coordinate_text import CoordinatePair, parse_coordinate_pair

REYKJAVIK = CoordinatePair(latitude=64.1466, longitude=-21.9426)


@pytest.mark.parametrize(
    "typed_text",
    [
        "64.1466, -21.9426",
        "64.1466 -21.9426",
        "64.1466;-21.9426",
        "  64.1466,-21.9426  ",
        "64.1466° N, 21.9426° W",
        "N64.1466 W21.9426",
        "N 64.1466, W 21.9426",
        "21.9426W 64.1466N",
        "https://www.google.com/maps/@64.1466,-21.9426,15z",
        "https://www.google.com/maps/place/Hallgrimskirkja/@64.14,-21.92,17z/data=!3d64.1466!4d-21.9426",
        "https://maps.google.com/?q=64.1466,-21.9426",
    ],
)
def test_common_decimal_and_map_link_forms_are_read(typed_text: str) -> None:
    """Every spelling of the Reykjavik point gives the same latitude and longitude."""
    assert parse_coordinate_pair(text=typed_text) == REYKJAVIK


def test_degrees_minutes_and_seconds_are_converted_to_decimal_degrees() -> None:
    """64°08'48" is 64 + 8/60 + 48/3600 degrees, and west is negative."""
    pair = parse_coordinate_pair(text="64°08'48\"N 21°56'33\"W")

    assert pair is not None
    assert pair.latitude == pytest.approx(64.14667, abs=1e-5)
    assert pair.longitude == pytest.approx(-21.9425, abs=1e-5)


@pytest.mark.parametrize(
    "typed_text",
    [
        "3251 s mia",
        "Lyngen Alps",
        "New York 40 -74",
        "100 20000",
        "64.1466",
        "91, 20",
        "20, 181",
        "64°75'N 21°56'W",
        "64 N 21",
        "-64.1 W 21.9 E",
        "64.1466, -21.9426, 5",
    ],
)
def test_text_that_is_not_a_clear_valid_pair_is_left_to_the_name_search(typed_text: str) -> None:
    """Names, addresses, lone numbers, out-of-range values, and unclear hemispheres are not points."""
    assert parse_coordinate_pair(text=typed_text) is None
