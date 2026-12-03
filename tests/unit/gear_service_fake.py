"""A `GearService` stand-in for the session and tool registry tests.

`ToolRegistryService` stores gear cards through `GearService`, and
`SessionService` reads a session's cards and applies their buttons through it. The
fake returns the cards a test sets and records every call, so those tests
check what the session code asked for without a database.
"""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from backend.schemas.gear_models import GearCardDetails, GearMentions, GearProposal
from backend.user.gear_review_service import GearIssue
from backend.user.gear_service import GearCardsOffer


def build_gear_proposal(*, session_id: UUID, display_name: str = "Sony ILCE-7M4") -> GearProposal:
    """Build one stored Save card for a Sony E camera body."""
    return GearProposal(
        gear_proposal_id=uuid4(),
        session_id=session_id,
        gear_type="camera",
        item_id=uuid4(),
        gear_details=GearCardDetails(
            display_name=display_name,
            maker="Sony",
            model="ILCE-7M4",
            mount_name="Sony E",
            crop_factor=1,
        ),
        card_state="save_offered",
        quantity=1,
        created_at=datetime(year=2026, month=10, day=16, tzinfo=UTC),
    )


class FakeGearService:
    """Returns the cards a test sets and records what the session code asked for.

    Attributes:
        offered_gear_proposals: The cards `propose_gear_cards` returns.
        offered_issues: The missing facts `propose_gear_cards` returns.
        session_gear_proposals: The cards `list_gear_proposals` returns.
        proposed_gear_mentions: Every `GearMentions` passed to `propose_gear_cards`.
        saved_cards: Every `(gear_proposal_id, quantity)` passed to Save.
        unarchived_card_ids: Every card id passed to Unarchive.
    """

    def __init__(self) -> None:
        """Start with no cards and no recorded calls."""
        self.offered_gear_proposals: list[GearProposal] = []
        self.offered_issues: list[GearIssue] = []
        self.session_gear_proposals: list[GearProposal] = []
        self.proposed_gear_mentions: list[GearMentions] = []
        self.saved_cards: list[tuple[UUID, int]] = []
        self.unarchived_card_ids: list[UUID] = []

    def propose_gear_cards(
        self, *, person_id: UUID, session_id: UUID, gear_mentions: GearMentions
    ) -> GearCardsOffer:
        """Record the mentions and return the configured cards and issues."""
        del person_id, session_id
        self.proposed_gear_mentions.append(gear_mentions)
        return GearCardsOffer(
            gear_proposals=self.offered_gear_proposals, issues=self.offered_issues
        )

    def list_gear_proposals(self, *, session_id: UUID) -> list[GearProposal]:
        """Return the configured cards of the session."""
        del session_id
        return self.session_gear_proposals

    def save_gear_proposal(
        self, *, person_id: UUID, session_id: UUID, gear_proposal_id: UUID, quantity: int
    ) -> None:
        """Record which card was saved with which count."""
        del person_id, session_id
        self.saved_cards.append((gear_proposal_id, quantity))

    def unarchive_gear_proposal(
        self, *, person_id: UUID, session_id: UUID, gear_proposal_id: UUID
    ) -> None:
        """Record which card was unarchived."""
        del person_id, session_id
        self.unarchived_card_ids.append(gear_proposal_id)
