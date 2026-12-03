"""HTTP routes that suggest cities and addresses while a person types.

`GET /api/places/cities?query=mia` returns the city suggestions and
`GET /api/places/addresses?query=3251 s mia` returns the address suggestions
that `PhotonPlaceSearchService` finds. `main.py` stores one service on the app.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from backend.place.photon_place_search_service import PhotonPlaceSearchService
from backend.schemas.gear_models import CitySuggestion
from backend.schemas.models import AddressSuggestion

places_router = APIRouter(prefix="/places", tags=["Places"])

MAXIMUM_CITY_SUGGESTIONS = 8
MAXIMUM_ADDRESS_SUGGESTIONS = 8


def photon_place_search_service_from_app(request: Request) -> PhotonPlaceSearchService:
    """Return the `PhotonPlaceSearchService` built when the process started."""
    return request.app.state.photon_place_search_service


@places_router.get(path="/cities", response_model=list[CitySuggestion])
def search_cities(
    *,
    query: Annotated[str, Query(max_length=100)],
    photon_place_search_service: Annotated[
        PhotonPlaceSearchService, Depends(dependency=photon_place_search_service_from_app)
    ],
) -> list[CitySuggestion]:
    """Return cities that match the text typed so far.

    Args:
        query: The text typed so far. Under two characters returns no suggestions.
        photon_place_search_service: The process-wide Photon search service.
    """
    return photon_place_search_service.search_cities(
        query=query, limit=MAXIMUM_CITY_SUGGESTIONS
    )


@places_router.get(path="/addresses", response_model=list[AddressSuggestion])
def search_addresses(
    *,
    query: Annotated[str, Query(max_length=200)],
    photon_place_search_service: Annotated[
        PhotonPlaceSearchService, Depends(dependency=photon_place_search_service_from_app)
    ],
) -> list[AddressSuggestion]:
    """Return addresses and landmarks that match the text typed so far.

    Args:
        query: The text typed so far. Under two characters returns no suggestions.
        photon_place_search_service: The process-wide Photon search service.
    """
    return photon_place_search_service.search_addresses(
        query=query, limit=MAXIMUM_ADDRESS_SUGGESTIONS
    )
