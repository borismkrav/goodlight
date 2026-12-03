"""Read a latitude and longitude that a person typed or pasted into a place search box.

A search service that matches place names cannot find "64.1466, -21.9426": the
text has no words, so it returns whatever place name looks closest. This module
recognises the common ways a coordinate pair is written, so the search can
treat it as a point and not as a name. It remembers nothing between calls, so
everything here is a plain function.

Forms that are read (the first number or hemisphere pair is the latitude unless
a hemisphere letter says otherwise):

- Decimal degrees: `64.1466, -21.9426`, `64.1466 -21.9426`, `64.1466° N, 21.9426° W`.
- A hemisphere letter in front: `N64.1466 W21.9426`.
- Degrees, minutes and seconds: `64°08'48"N 21°56'33"W`.
- A Google Maps link that holds a point: `https://www.google.com/maps/@64.1466,-21.9426,15z`.
"""

import re
from dataclasses import dataclass

MAXIMUM_LATITUDE_DEGREES = 90.0
MAXIMUM_LONGITUDE_DEGREES = 180.0
MAXIMUM_MINUTES_OR_SECONDS = 60.0

_NUMBER = r"\d+(?:\.\d+)?"

# Degrees, optionally followed by minutes (marked with an apostrophe) and
# seconds. Minutes need their apostrophe, because without it "64.1466 21.9426"
# would be read as 64 degrees and 21 minutes.
_DEGREES_MINUTES_SECONDS = rf"""
    (?P<sign>[+\-−–])?\s*
    (?P<degrees>\d{{1,3}}(?:\.\d+)?)\s*[°º]?\s*
    (?:
        (?P<minutes>{_NUMBER})\s*['′’]\s*
        (?:(?P<seconds>{_NUMBER})\s*(?:["″”]|''|′′|’’)?\s*)?
    )?
"""

# `N64.1466`: the hemisphere letter comes first, so no letter may follow.
_COMPONENT_WITH_LETTER_FIRST = re.compile(
    pattern=rf"(?P<hemisphere>[NSEW])\s*{_DEGREES_MINUTES_SECONDS}",
    flags=re.IGNORECASE | re.VERBOSE,
)
# `64.1466 N` or `64.1466`: the hemisphere letter, if any, comes last.
_COMPONENT_WITH_LETTER_LAST = re.compile(
    pattern=rf"{_DEGREES_MINUTES_SECONDS}(?P<hemisphere>[NSEW])?",
    flags=re.IGNORECASE | re.VERBOSE,
)
_SEPARATOR = re.compile(pattern=r"[\s,;/]*")
# A pair of plain whole numbers with only spaces between them, such as the
# house number and postcode in "100 20000", must not be read as a point. Every
# real coordinate form has at least one of these marks.
_COORDINATE_MARK = re.compile(pattern=r"""[.,;°º′’″”'"NSEW]""", flags=re.IGNORECASE)

_MAP_LINK_POINT_PATTERNS = (
    # The pin that was placed, which is the point the link is about.
    re.compile(pattern=rf"!3d(-?{_NUMBER})!4d(-?{_NUMBER})"),
    re.compile(pattern=rf"[?&](?:q|ll|query|center)=(-?{_NUMBER})(?:,|%2C)\+?(-?{_NUMBER})"),
    # The centre of the map window, used when the link holds no pin.
    re.compile(pattern=rf"@(-?{_NUMBER}),(-?{_NUMBER})"),
)


@dataclass(frozen=True)
class CoordinatePair:
    """A point on Earth in decimal degrees.

    Attributes:
        latitude: Degrees north of the equator, negative in the south.
        longitude: Degrees east of Greenwich, negative in the west.
    """

    latitude: float
    longitude: float


@dataclass(frozen=True)
class _CoordinateComponent:
    """One half of a coordinate pair, before it is known whether it is the latitude or the longitude."""

    degrees: float
    hemisphere_letter: str | None


def parse_coordinate_pair(*, text: str) -> CoordinatePair | None:
    """Return the latitude and longitude written in `text`, or None when it is not a coordinate pair.

    The search box sends every typed query here first. Returning None for
    anything that is not clearly a pair, and for numbers outside the range of
    Earth (latitude beyond 90 or longitude beyond 180), leaves a street
    address such as "3251 s mia" to the normal name search.

    Args:
        text: What the person typed or pasted.

    Returns:
        The point, or None.
    """
    trimmed_text = text.strip()
    if trimmed_text.lower().startswith("http"):
        trimmed_text = _find_point_inside_map_link(map_link=trimmed_text)
    if not _COORDINATE_MARK.search(string=trimmed_text):
        return None
    components = _split_into_two_components(text=trimmed_text)
    if components is None:
        return None
    return _assign_latitude_and_longitude(components=components)


def _find_point_inside_map_link(*, map_link: str) -> str:
    """Return the "latitude,longitude" text inside a map link, or the link unchanged when it has none.

    Args:
        map_link: A pasted address that starts with `http`.

    Returns:
        Text such as `64.1466,-21.9426`, which the pair reader understands.
    """
    for point_pattern in _MAP_LINK_POINT_PATTERNS:
        point_match = point_pattern.search(string=map_link)
        if point_match is not None:
            return f"{point_match.group(1)},{point_match.group(2)}"
    return map_link


def _split_into_two_components(*, text: str) -> list[_CoordinateComponent] | None:
    """Read exactly two coordinate components from the whole text.

    Args:
        text: The trimmed text.

    Returns:
        The two components in the order written, or None when the text holds
        anything else before, between, or after them.
    """
    components: list[_CoordinateComponent] = []
    position = 0
    while len(components) < 2:
        component_match = _COMPONENT_WITH_LETTER_FIRST.match(string=text, pos=position)
        if component_match is None:
            component_match = _COMPONENT_WITH_LETTER_LAST.match(string=text, pos=position)
        if component_match is None:
            return None
        component = _read_component(component_match=component_match)
        if component is None:
            return None
        components.append(component)
        separator_match = _SEPARATOR.match(string=text, pos=component_match.end())
        position = separator_match.end() if separator_match else component_match.end()
    if position != len(text):
        return None
    return components


def _read_component(*, component_match: re.Match[str]) -> _CoordinateComponent | None:
    """Turn one matched component into signed decimal degrees.

    A component is rejected when its minutes or seconds are 60 or more, or when
    it carries both a minus sign and a south or west letter, because those two
    signs would cancel or repeat each other.

    Args:
        component_match: A match of either component pattern.

    Returns:
        The component, or None when it is not a valid angle.
    """
    minutes = float(component_match.group("minutes") or 0)
    seconds = float(component_match.group("seconds") or 0)
    if minutes >= MAXIMUM_MINUTES_OR_SECONDS or seconds >= MAXIMUM_MINUTES_OR_SECONDS:
        return None
    unsigned_degrees = float(component_match.group("degrees")) + minutes / 60 + seconds / 3600
    hemisphere_letter = component_match.group("hemisphere")
    hemisphere_letter = hemisphere_letter.upper() if hemisphere_letter else None
    has_minus_sign = component_match.group("sign") in {"-", "−", "–"}
    is_south_or_west = hemisphere_letter in {"S", "W"}
    if has_minus_sign and is_south_or_west:
        return None
    is_negative = has_minus_sign or is_south_or_west
    signed_degrees = -unsigned_degrees if is_negative else unsigned_degrees
    return _CoordinateComponent(degrees=signed_degrees, hemisphere_letter=hemisphere_letter)


def _assign_latitude_and_longitude(*, components: list[_CoordinateComponent]) -> CoordinatePair | None:
    """Decide which component is the latitude and check both are on Earth.

    With hemisphere letters, N and S mark the latitude and E and W the
    longitude, in either order. With none, the first number is the latitude, as
    in "64.1466, -21.9426". One letter on one component only is rejected,
    because the other component's role would be a guess.

    Args:
        components: The two components in the order written.

    Returns:
        The point, or None when the roles are unclear or a value is out of range.
    """
    first_component, second_component = components
    first_letter = first_component.hemisphere_letter
    second_letter = second_component.hemisphere_letter
    has_no_letters = first_letter is None and second_letter is None
    is_latitude_then_longitude = first_letter in {"N", "S"} and second_letter in {"E", "W"}
    is_longitude_then_latitude = first_letter in {"E", "W"} and second_letter in {"N", "S"}
    if has_no_letters or is_latitude_then_longitude:
        latitude_component, longitude_component = first_component, second_component
    elif is_longitude_then_latitude:
        latitude_component, longitude_component = second_component, first_component
    else:
        return None
    if abs(latitude_component.degrees) > MAXIMUM_LATITUDE_DEGREES:
        return None
    if abs(longitude_component.degrees) > MAXIMUM_LONGITUDE_DEGREES:
        return None
    return CoordinatePair(
        latitude=latitude_component.degrees, longitude=longitude_component.degrees
    )
