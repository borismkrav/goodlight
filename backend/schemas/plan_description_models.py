"""The request body that saves a plan's description.

This is a pure Pydantic model with no I/O. A plan's description is written in
the same rich-text editor as a note, so the body has the same two parts: the
editor's saved state (a Lexical editor state, stored as JSON) and the same
content as plain text. The rules that hold for every caller live here, so the
route answers 422 with a reason the screen can show before the database checks
in `R__planner.plan.sql` would refuse the same value.
"""

from typing import Any

from pydantic import BaseModel, Field, field_validator

from backend.schemas.editor_state_rules import require_editor_state_within_size

DESCRIPTION_TEXT_MAX_CHARACTERS = 10000
DESCRIPTION_JSON_MAX_CHARACTERS = 100000


class PlanDescriptionUpdate(BaseModel):
    """The body of the request that saves a plan's description, always the whole text.

    The editor sends both fields on every save, so the stored columns always
    equal what the editor showed. A body whose text is blank removes the
    description, because the plan screen and the PDF show a description only
    when it has text.

    Attributes:
        base_description_revision: The plan's `description_revision` when the
            editor opened. The save is refused with 409 when the plan has a
            newer revision, because another tab saved it in the meantime.
        description_json: The editor's saved state. It must have a `root` key,
            which is where an editor state starts.
        description_text: The same content as plain text, at most 10,000
            characters.
    """

    base_description_revision: int = Field(ge=1)
    description_json: dict[str, Any]
    description_text: str = Field(default="", max_length=DESCRIPTION_TEXT_MAX_CHARACTERS)

    @field_validator("description_json")
    @classmethod
    def check_description_json_is_an_editor_state(
        cls, description_json: dict[str, Any]
    ) -> dict[str, Any]:
        """Accept only an object that has a `root` and fits the size cap.

        A body without `root` would be stored and then fail to open in the
        editor, so `require_editor_state_within_size` refuses it with a 422.

        Args:
            description_json: The editor state as sent.

        Returns:
            The same editor state.

        Raises:
            ValueError: The state has no `root`, or its JSON text is longer
                than 100,000 characters.
        """
        return require_editor_state_within_size(
            editor_state=description_json, max_characters=DESCRIPTION_JSON_MAX_CHARACTERS
        )

    @property
    def has_text(self) -> bool:
        """Say whether the description holds any text besides whitespace."""
        return self.description_text.strip() != ""
