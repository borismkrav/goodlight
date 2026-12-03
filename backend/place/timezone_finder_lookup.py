"""Compute an IANA timezone from coordinates with timezonefinder.

`TimezoneFinderLookup` is the only module that imports timezonefinder.
`PlaceResolutionService` calls it when a city is not already in
`caches.locality`. The locality row then stores the name, so this lookup does not
run again for that city.
"""

from timezonefinder import TimezoneFinder


class TimezoneFinderLookup:
    """Return the timezone that contains a latitude and longitude.

    The finder is built once and reused. Building it reads a local dataset
    and does not call a network service.
    """

    def __init__(self) -> None:
        """Build the timezonefinder index used by later lookups."""
        self._timezone_finder = TimezoneFinder()

    def timezone_name(self, *, latitude: float, longitude: float) -> str | None:
        """Return the IANA timezone for this point.

        A point in the ocean can have no timezone. The caller treats that as
        an unresolved place instead of storing a city with a blank timezone.

        Args:
            latitude: The point's latitude.
            longitude: The point's longitude.

        Returns:
            The timezone name, such as `Europe/Lisbon`, or None.
        """
        return self._timezone_finder.timezone_at(lat=latitude, lng=longitude)
