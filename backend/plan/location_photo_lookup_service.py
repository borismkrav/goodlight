"""Look up one reference photo for a confirmed place.

`LocationPhotoLookupService` returns a thumbnail URL a location card can
show. It asks Wikimedia Commons for a geotagged file near the confirmed
coordinates, then falls back to a title search on the place name. `photo_for_city`
finds a skyline-style photo for a city instead. A missing photo is a normal
result and does not fail the location search.

Wikimedia's robot policy answers 403 to a User-Agent that does not say how to
reach the operator, so `build_wikimedia_user_agent_from_env` builds the header
from the `WIKIMEDIA_CONTACT` setting and the service sends it on every request.
"""

import logging
import os
from typing import Any

import httpx
from dotenv import load_dotenv

logger = logging.getLogger(name=__name__)

COMMONS_API_URL = "https://commons.wikimedia.org/w/api.php"
NEAR_RADIUS_METERS = 1000
WIDE_RADIUS_METERS = 10000
WIKIMEDIA_CONTACT_VARIABLE = "WIKIMEDIA_CONTACT"
USER_AGENT_APPLICATION_NAME = "goodlight/1.0"


def build_wikimedia_user_agent_from_env() -> str:
    """Build the User-Agent header for Wikimedia Commons from `WIKIMEDIA_CONTACT`.

    Wikimedia's robot policy (https://w.wiki/4wJS) blocks a request whose
    User-Agent has no email address or web address of the person running the
    app. Without the contact, every Commons request is answered with 403 and
    no place card gets a photo. `load_dotenv()` copies a local `.env` into the
    environment first, the same as the other settings. A missing variable
    does not stop the app; it logs a warning and sends the header without a
    contact, so the 403 is explained at startup instead of once per place.

    Returns:
        A header such as `goodlight/1.0 (you@example.com)`, or the
        bare application name when the variable is not set.
    """
    load_dotenv()
    contact = os.getenv(WIKIMEDIA_CONTACT_VARIABLE, "").strip()
    if not contact:
        logger.warning(
            msg=(
                f"{WIKIMEDIA_CONTACT_VARIABLE} is not set, so Wikimedia Commons "
                "will refuse photo lookups with 403. Set it to an email address "
                "or a web address."
            )
        )
        return USER_AGENT_APPLICATION_NAME
    return f"{USER_AGENT_APPLICATION_NAME} ({contact})"


class LocationPhotoLookupService:
    """Look up one thumbnail URL for a confirmed place.

    The HTTP client is injected so tests can replace the network call. Photos
    come from Wikimedia Commons.
    """

    def __init__(
        self, *, user_agent: str, http_client: httpx.Client | None = None
    ) -> None:
        """Store the User-Agent and the HTTP client used for photo requests.

        Args:
            user_agent: The header Wikimedia requires, with a contact in it.
                `build_wikimedia_user_agent_from_env` builds it.
            http_client: Shared client. When omitted, one is created here.
        """
        self._user_agent = user_agent
        self._http_client = http_client or httpx.Client(timeout=10.0)
        self._owns_http_client = http_client is None

    def close(self) -> None:
        """Close the HTTP client when this service created it."""
        if self._owns_http_client:
            self._http_client.close()

    def photo_for_place(
        self, *, latitude: float, longitude: float, place_name: str
    ) -> str | None:
        """Return a thumbnail URL near the place, or None.

        The lookup asks Wikimedia Commons. The first search uses 1 km, then
        10 km. If both are empty, the place name is searched as a title.

        Args:
            latitude: The confirmed place latitude.
            longitude: The confirmed place longitude.
            place_name: The confirmed place name for the title fallback.

        Returns:
            A thumbnail URL, or None when no photo is found.
        """
        near_photo_url = self._photo_near_coordinates(
            latitude=latitude,
            longitude=longitude,
            radius_meters=NEAR_RADIUS_METERS,
        )
        if near_photo_url is not None:
            return near_photo_url
        wide_photo_url = self._photo_near_coordinates(
            latitude=latitude,
            longitude=longitude,
            radius_meters=WIDE_RADIUS_METERS,
        )
        if wide_photo_url is not None:
            return wide_photo_url
        return self._photo_by_place_name(place_name=place_name)

    def photo_for_city(
        self, *, latitude: float, longitude: float, city_name: str
    ) -> str | None:
        """Return a thumbnail URL that shows the city, or None.

        A city centre is not a photo spot, so a 1 km search around it
        returns an arbitrary file. The first search is the title search
        "<city> skyline", which returns a recognisable view of the city. If
        that is empty, the 10 km search around the city point is used.

        Args:
            latitude: The city latitude.
            longitude: The city longitude.
            city_name: The city name for the title search.

        Returns:
            A thumbnail URL, or None when no photo is found.
        """
        skyline_photo_url = self._photo_by_place_name(
            place_name=f"{city_name} skyline"
        )
        if skyline_photo_url is not None:
            return skyline_photo_url
        return self._photo_near_coordinates(
            latitude=latitude,
            longitude=longitude,
            radius_meters=WIDE_RADIUS_METERS,
        )

    def _photo_near_coordinates(
        self, *, latitude: float, longitude: float, radius_meters: int
    ) -> str | None:
        """Return the first Commons thumbnail within `radius_meters`."""
        return self._query_first_commons_thumbnail(
            generator_parameters={
                "generator": "geosearch",
                "ggscoord": f"{latitude}|{longitude}",
                "ggsradius": str(radius_meters),
                "ggsnamespace": "6",
                "ggslimit": "1",
            }
        )

    def _photo_by_place_name(self, *, place_name: str) -> str | None:
        """Return the first Commons thumbnail whose title matches the place name."""
        return self._query_first_commons_thumbnail(
            generator_parameters={
                "generator": "search",
                "gsrsearch": place_name,
                "gsrnamespace": "6",
                "gsrlimit": "1",
            }
        )

    def _query_first_commons_thumbnail(
        self, *, generator_parameters: dict[str, str]
    ) -> str | None:
        """Send one Commons file query and return the first result's thumbnail URL.

        The coordinate search and the title search differ only in their
        generator, the part of the query that picks which files come back.
        Everything else is the same: one file from namespace 6 (files), its
        image URL at 640 pixels wide, and the User-Agent with a contact that
        Wikimedia requires.

        Args:
            generator_parameters: The generator and its settings, such as
                `geosearch` with a point and a radius.

        Returns:
            The thumbnail URL, or None when the query found no file.

        Raises:
            httpx.HTTPStatusError: Commons answered with an error status.
        """
        response = self._http_client.get(
            url=COMMONS_API_URL,
            params={
                "action": "query",
                "format": "json",
                **generator_parameters,
                "prop": "imageinfo",
                "iiprop": "url",
                "iiurlwidth": "640",
            },
            headers={"User-Agent": self._user_agent},
        )
        response.raise_for_status()
        return self._first_thumbnail_url(payload=response.json())

    def _first_thumbnail_url(self, *, payload: dict[str, Any]) -> str | None:
        """Read the first page's thumbnail URL from a Commons query response."""
        pages = payload.get("query", {}).get("pages", {})
        if not isinstance(pages, dict):
            return None
        for page in pages.values():
            if not isinstance(page, dict):
                continue
            image_info_list = page.get("imageinfo")
            if not isinstance(image_info_list, list) or not image_info_list:
                continue
            image_info = image_info_list[0]
            if not isinstance(image_info, dict):
                continue
            thumbnail_url = image_info.get("thumburl") or image_info.get("url")
            if isinstance(thumbnail_url, str) and thumbnail_url:
                return thumbnail_url
        return None
