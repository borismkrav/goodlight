"""HTTP routes for a person's contact list of participants.

The Contacts page lists the person's contacts, saves a new one, saves a
change to one, archives or unarchives one, and deletes one. The Add contact and
Edit contact forms upload an avatar with `PUT /api/participants/{id}/photo`,
remove it with `DELETE` on the same path, and every avatar loads the image from
`GET` on that path. Every route except the photo `GET` reads the person from the
`X-Person-Id` header through `PersonIdDependency` and passes it to
`ParticipantService` as the owner, so one person cannot read or change another
person's contacts: a contact of someone else answers 404, the same as a contact
that does not exist. The photo `GET` has no header, because an `<img>` tag
cannot send one; it finds the photo by the contact's random id, the same as a
person's profile photo. The functions are plain `def` so FastAPI runs the
blocking database calls on a worker thread. `ParticipantNotFound` is turned into
a 404 by `plan_error_handlers.py`, so the routes do not catch it.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile

from backend.api.image_upload import (
    build_immutable_image_response,
    read_image_upload_within_limit,
)
from backend.api.person_dependencies import PersonIdDependency
from backend.schemas.participant_models import (
    Participant,
    ParticipantArchivedEntry,
    ParticipantEntry,
)
from backend.user.participant_service import ParticipantService
from backend.user.person_photo_image import PERSON_PHOTO_MEDIA_TYPE

participant_router = APIRouter(prefix="/participants", tags=["Participants"])


def participant_service_from_app(request: Request) -> ParticipantService:
    """Return the `ParticipantService` built when the process started.

    `main.py` stores that one instance on the app, so a route does not open a
    new Postgres connection.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide participant service.
    """
    return request.app.state.participant_service


ParticipantServiceDependency = Annotated[
    ParticipantService, Depends(dependency=participant_service_from_app)
]


@participant_router.get(path="", response_model=list[Participant])
def list_participants(
    *,
    person_id: PersonIdDependency,
    participant_service: ParticipantServiceDependency,
) -> list[Participant]:
    """Return every contact of the person, archived ones included, oldest first."""
    return participant_service.list_participants(owner_person_id=person_id)


@participant_router.post(path="", response_model=Participant, status_code=201)
def create_participant(
    *,
    body: ParticipantEntry,
    person_id: PersonIdDependency,
    participant_service: ParticipantServiceDependency,
) -> Participant:
    """Save a new contact and return it with its id.

    A body with neither a first name nor a last name, an address listed twice,
    or a value over its length cap is a 422.
    """
    return participant_service.create_participant(
        owner_person_id=person_id, participant_entry=body
    )


@participant_router.get(path="/{participant_id}", response_model=Participant)
def get_participant(
    *,
    participant_id: UUID,
    person_id: PersonIdDependency,
    participant_service: ParticipantServiceDependency,
) -> Participant:
    """Return one contact.

    Raises:
        ParticipantNotFound: The person has no contact with this id (HTTP 404).
    """
    return participant_service.get_participant(
        owner_person_id=person_id, participant_id=participant_id
    )


@participant_router.put(path="/{participant_id}", response_model=Participant)
def update_participant(
    *,
    body: ParticipantEntry,
    participant_id: UUID,
    person_id: PersonIdDependency,
    participant_service: ParticipantServiceDependency,
) -> Participant:
    """Replace the contact's names, notes, and ways to be reached, and return it.

    Raises:
        ParticipantNotFound: The person has no contact with this id (HTTP 404).
    """
    return participant_service.update_participant(
        owner_person_id=person_id,
        participant_id=participant_id,
        participant_entry=body,
    )


@participant_router.put(path="/{participant_id}/archived", response_model=Participant)
def set_participant_archived(
    *,
    body: ParticipantArchivedEntry,
    participant_id: UUID,
    person_id: PersonIdDependency,
    participant_service: ParticipantServiceDependency,
) -> Participant:
    """Archive the contact or put it back, and return it.

    Raises:
        ParticipantNotFound: The person has no contact with this id (HTTP 404).
    """
    return participant_service.set_participant_archived(
        owner_person_id=person_id,
        participant_id=participant_id,
        is_archived=body.is_archived,
    )


@participant_router.put(path="/{participant_id}/photo", response_model=Participant)
def upload_participant_photo(
    *,
    photo: UploadFile,
    participant_id: UUID,
    person_id: PersonIdDependency,
    participant_service: ParticipantServiceDependency,
) -> Participant:
    """Save the uploaded file as the contact's avatar photo and return the contact.

    The browser sends the file as `multipart/form-data` in a field named
    `photo`. `read_image_upload_within_limit` refuses a file over the shared
    size limit without reading it whole into memory. The returned contact
    carries the new `photo_url`, which the form uses to update every avatar.

    Raises:
        HTTPException: 413 when the file is over the size limit.
        UnreadableImage: The file is not an image Pillow can open (HTTP 422).
        ParticipantNotFound: The person has no contact with this id (HTTP 404).
    """
    uploaded_image_bytes = read_image_upload_within_limit(
        uploaded_file=photo, file_noun="photo"
    )
    return participant_service.store_participant_photo(
        owner_person_id=person_id,
        participant_id=participant_id,
        uploaded_image_bytes=uploaded_image_bytes,
    )


@participant_router.delete(path="/{participant_id}/photo", response_model=Participant)
def remove_participant_photo(
    *,
    participant_id: UUID,
    person_id: PersonIdDependency,
    participant_service: ParticipantServiceDependency,
) -> Participant:
    """Remove the contact's avatar photo and return the contact.

    The returned contact has no `photo_url`, so every avatar shows initials
    again. Removing a photo that does not exist succeeds, because the contact
    ends up in the state the person asked for.

    Raises:
        ParticipantNotFound: The person has no contact with this id (HTTP 404).
    """
    return participant_service.remove_participant_photo(
        owner_person_id=person_id, participant_id=participant_id
    )


@participant_router.get(
    path="/{participant_id}/photo",
    response_class=Response,
    responses={200: {"content": {PERSON_PHOTO_MEDIA_TYPE: {}}}},
)
def get_participant_photo(
    *, participant_id: UUID, participant_service: ParticipantServiceDependency
) -> Response:
    """Send the contact's avatar photo as an image file.

    Avatars load this path in an `<img>` tag through `Participant.photo_url`.
    The route does not read `X-Person-Id`, because an `<img>` tag cannot send
    it. The response is the JPEG bytes themselves, not JSON, so the browser can
    show and cache it like any other image.

    Raises:
        HTTPException: 404 when the contact has no photo or the id is unknown.
    """
    participant_photo = participant_service.get_participant_photo(
        participant_id=participant_id
    )
    if participant_photo is None:
        raise HTTPException(status_code=404, detail="photo not found")
    return build_immutable_image_response(
        image_bytes=participant_photo.photo_bytes, media_type=PERSON_PHOTO_MEDIA_TYPE
    )


@participant_router.delete(path="/{participant_id}", status_code=204)
def delete_participant(
    *,
    participant_id: UUID,
    person_id: PersonIdDependency,
    participant_service: ParticipantServiceDependency,
) -> Response:
    """Delete the contact, and with it the person's place on every plan.

    Raises:
        ParticipantNotFound: The person has no contact with this id (HTTP 404).
    """
    participant_service.delete_participant(
        owner_person_id=person_id, participant_id=participant_id
    )
    return Response(status_code=204)
