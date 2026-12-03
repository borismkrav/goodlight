"""Main entry point for the application.

`uvicorn` loads `app` from this module. `lifespan` builds one `DbService`, a
`PlanService`, a `GearService`, a `PlanGearService`, a `ShotService`, a
`PlanNoteService`, a `ParticipantService`, a `PlanParticipantService`, a
`PlanReferenceService`, a `PlanCustomImageService`, a
`TimelineService`, a `SessionService` with its `ToolRegistryService`, a
`SunChartService`, a
`WeatherChartService`, a `UserService`, an `AgentArchetypeService`, a
`PhotonPlaceSearchService`, and a `PlanPdfExportService`
before the first request and stores them on the app. The routes read those
instances, so every request shares one Postgres connection. `AgentService` reads AWS settings on the first
model call, so a get or an approve does not need them. A new feature builds its
service in `lifespan` and adds its router with `include_router`. An exception
that leaves a route is turned into a JSON `detail` by
`unexpected_exception_handler`, so the client receives the exception message
instead of an empty 500. `add_response_compression` makes the API gzip large
responses for browsers that accept it.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, FastAPI
from starlette.middleware.gzip import GZipMiddleware

from backend.agent.agent_service import AgentService
from backend.agent.agent_tools.tool_registry_service import ToolRegistryService
from backend.api.agent_archetype_router import agent_archetypes_router
from backend.api.session_router import sessions_router
from backend.api.gear_router import gear_router
from backend.api.participant_router import participant_router
from backend.api.person_router import people_router
from backend.api.pinterest_router import pinterest_router
from backend.api.place_router import places_router
from backend.api.plan_custom_image_router import plan_custom_image_router
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.plan_export_router import plan_export_router
from backend.api.plan_gear_router import plan_gear_router
from backend.api.plan_note_router import plan_note_router
from backend.api.plan_participant_router import plan_participant_router
from backend.api.plan_reference_router import plan_reference_router
from backend.api.plan_router import plans_router
from backend.api.shot_router import shot_router
from backend.api.sun_chart_router import sun_chart_router
from backend.api.timeline_router import timeline_router
from backend.api.unexpected_exception_handler import unexpected_exception_handler
from backend.api.weather_chart_router import weather_chart_router
from backend.bin.session_service import SessionService
from backend.bin.db_service import DbService
from backend.place.nominatim_place_geocoder import NominatimPlaceGeocoder
from backend.place.photon_place_search_service import PhotonPlaceSearchService
from backend.place.place_resolution_service import PlaceResolutionService
from backend.place.timezone_finder_lookup import TimezoneFinderLookup
from backend.plan.location_candidate_service import LocationCandidateService
from backend.plan.location_photo_lookup_service import (
    LocationPhotoLookupService,
    build_wikimedia_user_agent_from_env,
)
from backend.pinterest.pinterest_service import (
    PinterestService,
    iterate_media_with_pinterest_dl,
)
from backend.plan.plan_custom_image_service import PlanCustomImageService
from backend.plan.plan_gear_service import PlanGearService
from backend.plan.plan_location_service import PlanLocationService
from backend.plan.plan_note_service import PlanNoteService
from backend.plan.plan_participant_service import PlanParticipantService
from backend.plan.plan_pdf_export_service import (
    PlanPdfExportService,
    build_frontend_base_url_from_env,
)
from backend.plan.plan_reference_service import PlanReferenceService
from backend.plan.plan_service import PlanService
from backend.plan.shoot_schedule_service import ShootScheduleService
from backend.plan.shot_service import ShotService
from backend.plan.sun_chart_service import SunChartService
from backend.plan.timeline_service import TimelineService
from backend.plan.weather_chart_service import WeatherChartService
from backend.user.agent_archetype_service import AgentArchetypeService
from backend.user.gear_review_service import GearReviewService
from backend.user.gear_service import GearService
from backend.user.participant_service import ParticipantService
from backend.user.user_service import UserService


def build_place_resolution_service(*, db_service: DbService) -> PlaceResolutionService:
    """Build the one place resolver the process uses.

    The plan service uses it to turn a city or a landmark into a cached place.
    The sun chart service and the session's tool registry use it to read a cached
    city's timezone and coordinates for the sun times. All of them receive
    this one instance, so the timezone index is built once.

    Args:
        db_service: The Postgres connection every service in the process shares.

    Returns:
        The place resolution service shared by the plan service, the sun chart
        service, and the tool registry.
    """
    return PlaceResolutionService(
        db_service=db_service,
        place_geocoder=NominatimPlaceGeocoder(user_agent="goodlight"),
        timezone_lookup=TimezoneFinderLookup(),
    )


def build_plan_service(
    *,
    db_service: DbService,
    place_resolution_service: PlaceResolutionService,
    agent_archetype_service: AgentArchetypeService,
    agent_service: AgentService,
) -> PlanService:
    """Build the one plan service the process uses.

    `lifespan` calls this before the first request. `AgentService` does not
    read AWS settings until the first `messages.create`, so a get or an
    approve does not need them. The place resolver is passed in so a plan
    can turn a city or a landmark into a cached place before location
    cards. The personality service is passed in so the schedule's follow-up
    question speaks in the voice the person picked. A script calls this same
    function and then `create_plan`, which is the path `POST /api/plans` uses.

    Args:
        db_service: The Postgres connection every service in the process shares.
        place_resolution_service: The place resolver the plan steps use.
        agent_archetype_service: Reads the personality a plan's person picked.
        agent_service: The one model client the process uses. The schedule
            step, the location search, and the plan service all call it.

    Returns:
        The plan service shared by every request.
    """
    shoot_schedule_service = ShootScheduleService(
        agent_service=agent_service,
        place_resolution_service=place_resolution_service,
        agent_archetype_service=agent_archetype_service,
    )
    plan_location_service = PlanLocationService(
        db_service=db_service,
        location_candidate_service=LocationCandidateService(
            agent_service=agent_service
        ),
        place_resolution_service=place_resolution_service,
        location_photo_lookup_service=LocationPhotoLookupService(
            user_agent=build_wikimedia_user_agent_from_env()
        ),
    )
    return PlanService(
        db_service=db_service,
        agent_service=agent_service,
        shoot_schedule_service=shoot_schedule_service,
        plan_location_service=plan_location_service,
    )


def build_session_service(
    *,
    db_service: DbService,
    plan_service: PlanService,
    gear_service: GearService,
    plan_gear_service: PlanGearService,
    shot_service: ShotService,
    plan_reference_service: PlanReferenceService,
    timeline_service: TimelineService,
    agent_archetype_service: AgentArchetypeService,
    place_resolution_service: PlaceResolutionService,
    agent_service: AgentService,
) -> SessionService:
    """Build the one session service the process uses, with its tool registry.

    The session service answers a message in any session, with or without a plan,
    with Claude and the tools of `ToolRegistryService`. Only the session service
    uses the registry, so it is built here and not in `lifespan`, and both
    share one `AgentService`. The plan service that `build_plan_service`
    built is passed in, because the session service checks a plan session through
    it and the plan tools read and change plans through it. The gear service
    is passed in because `save_gear` stores gear cards through it and the
    card buttons apply through it. The personality service is passed in
    because every reply speaks in the voice the person picked. The place
    resolver is passed in because `get_shoot_schedule` reads the plan's
    cached city to work out the day's sun times.

    Args:
        db_service: The Postgres connection every service in the process shares.
        plan_service: The plan service that checks a message, collects a
            plan's first schedule, builds a plan session's payload, and runs the
            plan tools.
        gear_service: The gear service that stores gear cards and applies
            their buttons.
        plan_gear_service: The plan gear service that `get_plan_gear` and
            `suggest_plan_gear` read and store a plan's kit list through.
        shot_service: The shot service that `get_shot_context` and
            `suggest_shots` read and store a plan's shot list through.
        plan_reference_service: The plan reference service that
            `get_plan_references` and `get_shot_context` read the mood board
            captions through.
        timeline_service: The timeline service that `get_day_context` and
            `suggest_day_timeline` read and store a plan's shoot-day steps
            through.
        agent_archetype_service: Reads the personality the person picked.
        place_resolution_service: Reads a plan's cached city for the sun times
            of `get_shoot_schedule`.
        agent_service: The one model client the process uses. The session
            service and the tool registry both call it.

    Returns:
        The session service shared by every request.
    """
    tool_registry_service = ToolRegistryService(
        plan_service=plan_service,
        gear_service=gear_service,
        plan_gear_service=plan_gear_service,
        shot_service=shot_service,
        plan_reference_service=plan_reference_service,
        timeline_service=timeline_service,
        db_service=db_service,
        agent_service=agent_service,
        place_resolution_service=place_resolution_service,
    )
    return SessionService(
        db_service=db_service,
        agent_service=agent_service,
        plan_service=plan_service,
        gear_service=gear_service,
        tool_registry_service=tool_registry_service,
        agent_archetype_service=agent_archetype_service,
    )


def build_gear_service(*, db_service: DbService) -> GearService:
    """Build the one gear service the process uses.

    The gear service shares the plan service's `DbService`, so the app keeps
    one Postgres connection. The gear review is built here and passed in, so
    a test can replace it.

    Args:
        db_service: The Postgres connection every service in the process shares.

    Returns:
        The gear service shared by every request and by the `save_gear` tool.
    """
    return GearService(
        db_service=db_service,
        gear_review_service=GearReviewService(db_service=db_service),
    )


# Responses smaller than this are sent as they are, because gzip saves almost
# nothing on them and still costs CPU time. The plan list is the case this
# exists for: hundreds of kilobytes of repetitive JSON.
GZIP_MINIMUM_SIZE_BYTES = 500


def add_response_compression(*, app: FastAPI) -> None:
    """Make the app gzip large responses for clients that accept gzip.

    The browser sends `Accept-Encoding: gzip` on every request. For a response
    of at least `GZIP_MINIMUM_SIZE_BYTES`, `GZipMiddleware` compresses the body
    and sets `Content-Encoding: gzip`, which shrinks the plan list roughly
    tenfold on the wire. The middleware leaves alone a response that already has
    a `Content-Encoding`, a request that does not accept gzip, and the content
    types that are already compressed (JPEG, PNG, WebP, `text/event-stream`),
    so the plan hero and reference images are sent unchanged.

    Args:
        app: The FastAPI application to add the middleware to.
    """
    app.add_middleware(GZipMiddleware, minimum_size=GZIP_MINIMUM_SIZE_BYTES)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open the services for the process, then close them on shutdown.

    FastAPI runs this once before the first request and resumes it when the
    process stops. Building here means every route shares one Postgres
    pool, and a bad `POSTGRES_*` value fails at startup. The plan, gear, user,
    personality, city search, and PDF export services are
    stored on `app.state` because that is where the routes read them. The PDF
    export service starts Chromium only on the first export, so a machine
    without Chromium still starts the app. Closing on the way out closes that
    browser, logs out of Postgres, and closes the HTTP client instead of
    leaving them until the process exits.

    Args:
        app: The FastAPI application the routes are registered on.
    """
    db_service = DbService()
    http_client = httpx.Client()
    place_resolution_service = build_place_resolution_service(db_service=db_service)
    agent_service = AgentService(db_service=db_service)
    app.state.agent_archetype_service = AgentArchetypeService(
        db_service=db_service,
        agent_service=agent_service,
    )
    app.state.plan_service = build_plan_service(
        db_service=db_service,
        place_resolution_service=place_resolution_service,
        agent_archetype_service=app.state.agent_archetype_service,
        agent_service=agent_service,
    )
    app.state.sun_chart_service = SunChartService(
        plan_service=app.state.plan_service,
        place_resolution_service=place_resolution_service,
    )
    app.state.weather_chart_service = WeatherChartService(
        plan_service=app.state.plan_service,
        place_resolution_service=place_resolution_service,
        http_client=http_client,
    )
    app.state.gear_service = build_gear_service(db_service=db_service)
    app.state.plan_gear_service = PlanGearService(
        db_service=db_service, gear_service=app.state.gear_service
    )
    app.state.shot_service = ShotService(
        db_service=db_service,
        plan_gear_service=app.state.plan_gear_service,
    )
    app.state.timeline_service = TimelineService(
        db_service=db_service,
        shot_service=app.state.shot_service,
        plan_service=app.state.plan_service,
    )
    app.state.plan_note_service = PlanNoteService(db_service=db_service)
    app.state.participant_service = ParticipantService(db_service=db_service)
    app.state.plan_participant_service = PlanParticipantService(db_service=db_service)
    app.state.plan_reference_service = PlanReferenceService(db_service=db_service)
    app.state.plan_custom_image_service = PlanCustomImageService(db_service=db_service)
    app.state.session_service = build_session_service(
        db_service=db_service,
        plan_service=app.state.plan_service,
        gear_service=app.state.gear_service,
        plan_gear_service=app.state.plan_gear_service,
        shot_service=app.state.shot_service,
        plan_reference_service=app.state.plan_reference_service,
        timeline_service=app.state.timeline_service,
        agent_archetype_service=app.state.agent_archetype_service,
        place_resolution_service=place_resolution_service,
        agent_service=agent_service,
    )
    app.state.user_service = UserService(db_service=db_service)
    app.state.photon_place_search_service = PhotonPlaceSearchService(
        http_client=http_client,
        user_agent="goodlight",
    )
    app.state.pinterest_service = PinterestService(
        http_client=http_client,
        iterate_media=iterate_media_with_pinterest_dl,
    )
    app.state.plan_pdf_export_service = PlanPdfExportService(
        frontend_base_url=build_frontend_base_url_from_env()
    )
    try:
        yield
    finally:
        await app.state.plan_pdf_export_service.close()
        http_client.close()
        db_service.close()


app = FastAPI(lifespan=lifespan)
app.add_exception_handler(
    exc_class_or_status_code=Exception,
    handler=unexpected_exception_handler,
)
register_plan_error_handlers(app)
add_response_compression(app=app)

# Page URLs such as `/plans` belong to the React app. Every API router
# is included here, under `/api`, so a page path and an API path never
# match. The dev server proxies only `/api`. A refresh of any page is a
# normal document request, and Vite serves `index.html` for it.
api_router = APIRouter(prefix="/api")
api_router.include_router(router=plans_router)
api_router.include_router(router=plan_gear_router)
api_router.include_router(router=shot_router)
api_router.include_router(router=plan_note_router)
api_router.include_router(router=plan_participant_router)
api_router.include_router(router=participant_router)
api_router.include_router(router=plan_reference_router)
api_router.include_router(router=pinterest_router)
api_router.include_router(router=plan_custom_image_router)
api_router.include_router(router=plan_export_router)
api_router.include_router(router=timeline_router)
api_router.include_router(router=sun_chart_router)
api_router.include_router(router=weather_chart_router)
api_router.include_router(router=sessions_router)
api_router.include_router(router=gear_router)
api_router.include_router(router=people_router)
api_router.include_router(router=places_router)
api_router.include_router(router=agent_archetypes_router)
app.include_router(router=api_router)
