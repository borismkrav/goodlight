"""Pydantic models for the picture a person uploads as a plan's hero."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class PlanCustomImage(BaseModel):
    """One row from `planner.plan_custom_image`: the custom hero picture of a plan.

    Only `GET /api/plans/{plan_id}/custom-image` sends the bytes of this model
    to the browser, so they leave the database only when a browser shows the
    hero. The plan itself carries `Plan.custom_image_url`, never the bytes.

    Attributes:
        plan_id: The plan the picture belongs to.
        image_bytes: The picture as a JPEG file.
        updated_at: When the picture was stored.
    """

    plan_id: UUID
    image_bytes: bytes
    updated_at: datetime


class ChangedPlanCustomImage(BaseModel):
    """The row `planner.upsert_plan_custom_image` and `planner.delete_plan_custom_image` return.

    Both functions return only the plan id of the picture they stored or
    deleted, so the picture's bytes are not copied back to the caller, which
    never reads them.

    Attributes:
        plan_id: The plan whose picture was stored or deleted.
    """

    plan_id: UUID
