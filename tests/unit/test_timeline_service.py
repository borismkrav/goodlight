"""Checks that `TimelineService` keeps a plan's shoot-day schedule honest: blocks, the location each block belongs to, and Claude's suggestions.

A fake database keeps the block rows in memory, a fake shot service
returns a fixed shot list and setup list, and a fake plan service returns a
fixed shoot window, so no Postgres is needed. A wrong rule here would put a
shot on the schedule twice, rewrite a shot's creative setup when a block moves
in time, leave a setup block longer or shorter than its shots, let a shot of a scheduled
setup be unscheduled alone, store a block
that ends before it starts, read `00:30` on a night shoot as the wrong day, or
report a block as being in the wrong location.
"""

from datetime import UTC, datetime, time, timedelta
from typing import cast
from uuid import UUID, uuid4

import pytest

from backend.bin.db_service import DbService
from backend.plan.plan_service import PlanService
from backend.plan.shot_service import ShotService
from backend.plan.timeline_service import (
    NO_LOCATION_NAME,
    PRODUCTION_LOCATION_NAME,
    TimelineEntryNotFound,
    TimelineRejected,
    TimelineService,
    find_location_name_of_block,
)
from backend.schemas.models import Plan, ShootSchedule
from backend.schemas.shot_models import Shot, ShotList, ShotLocation, ShotSetup
from backend.schemas.timeline_models import (
    NewTimelineEntry,
    TimelineEntry,
    TimelineEntryKind,
    TimelineEntryUpdate,
    TimelineSuggestion,
    TimelineTimeChange,
    TimelineTimeChanges,
)
from tests.unit.plan_service_support import build_stored_plan
from tests.unit.shot_service_fake import build_shot_row
from tests.unit.stored_function_db_fake import StoredFunctionDbFake
from tests.unit.timeline_service_fake import build_timeline_entry_row

PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
OTHER_PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a2")
ROOFTOP_LOCATION_ID = UUID("00000000-0000-0000-0000-0000000000f1")
NATURAL_LIGHT_SETUP_ID = UUID("00000000-0000-0000-0000-0000000000b1")
BACKLIT_SETUP_ID = UUID("00000000-0000-0000-0000-0000000000b2")
OTHER_PLAN_SETUP_ID = UUID("00000000-0000-0000-0000-0000000000b9")
SKYLINE_SHOT_ID = UUID("00000000-0000-0000-0000-0000000000c1")
PIER_SHOT_ID = UUID("00000000-0000-0000-0000-0000000000c2")
SILHOUETTE_SHOT_ID = UUID("00000000-0000-0000-0000-0000000000c3")
LOOSE_SHOT_ID = UUID("00000000-0000-0000-0000-0000000000c4")
OTHER_PLAN_SHOT_ID = UUID("00000000-0000-0000-0000-0000000000c9")
NOW = datetime(year=2026, month=10, day=19, hour=12, tzinfo=UTC)


class FixedShotListService:
    """Stand-in for `ShotService` that returns a fixed shot list for `PLAN_ID`.

    The shots, setups, and locations are plain lists a test may change, for
    example to remove a shot from the list. The service never writes to them,
    so a test can check that a schedule change left every shot's setup untouched.

    Attributes:
        locations: The plan's locations.
        shots: The plan's shots, as the Shots tab would show them.
        setups: The plan's setups.
    """

    def __init__(self) -> None:
        """Start with one location, two setups, and four shots.

        The natural light setup is at the Rooftop location and has two shots.
        The backlit setup has no location and one shot. The fourth shot is in
        no setup.
        """
        self.locations = [
            ShotLocation(
                shot_location_id=ROOFTOP_LOCATION_ID,
                plan_id=PLAN_ID,
                sequence=1,
                location_name="Rooftop",
                created_at=NOW,
            )
        ]
        self.setups = [
            ShotSetup(
                shot_setup_id=NATURAL_LIGHT_SETUP_ID,
                plan_id=PLAN_ID,
                sequence=1,
                setup_name="Natural light",
                shot_location_id=ROOFTOP_LOCATION_ID,
                created_at=NOW,
            ),
            ShotSetup(
                shot_setup_id=BACKLIT_SETUP_ID,
                plan_id=PLAN_ID,
                sequence=2,
                setup_name="Backlit sunset",
                shot_location_id=None,
                created_at=NOW,
            ),
        ]
        self.shots = [
            build_shot_row(
                shot_id=SKYLINE_SHOT_ID,
                plan_id=PLAN_ID,
                title="Skyline from the pier",
                shot_setup_id=NATURAL_LIGHT_SETUP_ID,
                sequence=1,
            ),
            build_shot_row(
                shot_id=PIER_SHOT_ID,
                plan_id=PLAN_ID,
                title="Pier detail",
                shot_setup_id=NATURAL_LIGHT_SETUP_ID,
                sequence=2,
            ),
            build_shot_row(
                shot_id=SILHOUETTE_SHOT_ID,
                plan_id=PLAN_ID,
                title="Silhouette",
                shot_setup_id=BACKLIT_SETUP_ID,
                sequence=1,
            ),
            build_shot_row(
                shot_id=LOOSE_SHOT_ID,
                plan_id=PLAN_ID,
                title="Loose idea",
                shot_setup_id=None,
                sequence=1,
            ),
        ]

    def list_shots(self, *, plan_id: UUID) -> list[Shot]:
        """Return the shots for `PLAN_ID`, and an empty list for any other plan."""
        if plan_id != PLAN_ID:
            return []
        return list(self.shots)

    def list_setups(self, *, plan_id: UUID) -> list[ShotSetup]:
        """Return the setups for `PLAN_ID`, and an empty list for any other plan."""
        if plan_id != PLAN_ID:
            return []
        return list(self.setups)

    def list_shot_list(self, *, plan_id: UUID) -> ShotList:
        """Return the locations, setups, and shots for `PLAN_ID`, and empty lists for any other plan."""
        if plan_id != PLAN_ID:
            return ShotList(locations=[], setups=[], shots=[])
        return ShotList(
            locations=list(self.locations),
            setups=list(self.setups),
            shots=list(self.shots),
        )


class FixedWindowPlanService:
    """Stand-in for `PlanService` that returns a plan with a fixed confirmed shoot window.

    Set `shoot_window` to None to act like a plan that has no confirmed
    schedule yet, so a clock time is read on the shoot date itself.

    Attributes:
        shoot_window: The (start, end) clock times of the plan's confirmed
            window, or None for a plan with no confirmed schedule.
    """

    def __init__(self, *, shoot_window: tuple[time, time] | None) -> None:
        """Keep the window to report."""
        self.shoot_window = shoot_window

    def get_plan(self, *, plan_id: UUID) -> Plan:
        """Return a confirmed plan with the fixed window, or a plan still collecting its schedule."""
        if self.shoot_window is None:
            return build_stored_plan()
        window_start_local, window_end_local = self.shoot_window
        return build_stored_plan(
            plan_status="approved",
            shoot_schedule_status="confirmed",
            shoot_schedule=ShootSchedule(
                subject="architecture",
                locality="Miami",
                window_start_local=window_start_local,
                window_end_local=window_end_local,
            ),
        )


class TimelineDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that keeps block rows in memory.

    Each method is named after the stored function it fakes and follows the
    same rule as the SQL. The fake also records the name of every stored
    function that ran, so a test can check that a batch is one call.

    Attributes:
        entries: Every stored block.
        shots: The plan's shots, which the setup rules read. A test points this
            at the same list the fixed shot service returns.
        called_function_names: The stored function names, in the order they ran.
    """

    def __init__(self) -> None:
        """Start with no rows and no recorded calls."""
        self.entries: list[TimelineEntry] = []
        self.shots: list[Shot] = []
        self.called_function_names: list[str] = []

    def _call_fake_method(self, *, sp_name: str, parameters: dict[str, object]) -> object:
        """Record the stored function name, then run the fake method for it."""
        self.called_function_names.append(sp_name.split(".")[-1])
        return super()._call_fake_method(sp_name=sp_name, parameters=parameters)

    def list_timeline_entries(self, *, plan_id: UUID) -> list[TimelineEntry]:
        """Return the blocks of the plan, earliest first, like the stored function."""
        plan_entries = [entry for entry in self.entries if entry.plan_id == plan_id]
        return sorted(
            plan_entries,
            key=lambda entry: (
                entry.start_minute_of_shoot_day,
                entry.end_minute_of_shoot_day,
                entry.created_at,
            ),
        )

    def insert_timeline_entry(self, **row_fields: object) -> TimelineEntry:
        """Store one row from the stored function's arguments and return it."""
        entry = build_timeline_entry_row(
            plan_id=cast(UUID, row_fields["plan_id"]),
            start_minute_of_shoot_day=cast(int, row_fields["start_minute_of_shoot_day"]),
            end_minute_of_shoot_day=cast(int, row_fields["end_minute_of_shoot_day"]),
            title=cast(str | None, row_fields["title"]),
            entry_kind=row_fields["entry_kind"],  # type: ignore[arg-type]
            shot_id=cast(UUID | None, row_fields["shot_id"]),
            shot_setup_id=cast(UUID | None, row_fields["shot_setup_id"]),
            is_locked=cast(bool, row_fields["is_locked"]),
            timeline_status=row_fields["timeline_status"],  # type: ignore[arg-type]
            created_at=NOW + timedelta(seconds=len(self.entries)),
        )
        self.entries.append(entry)
        return entry

    def insert_shot_setup_timeline_entry(
        self,
        *,
        plan_id: UUID,
        shot_setup_id: UUID,
        start_minute_of_shoot_day: int,
        end_minute_of_shoot_day: int,
        is_locked: bool,
    ) -> TimelineEntry:
        """Store a setup block and a 5-minute block for each accepted shot of the setup, like the SQL.

        A shot of the setup that already has a block that is not removed keeps
        that row, which is moved into its place. A setup with
        no accepted shot keeps the end it was given.
        """
        accepted_shots = sorted(
            (
                shot
                for shot in self.shots
                if shot.shot_setup_id == shot_setup_id and shot.shot_status == "accepted"
            ),
            key=lambda shot: shot.sequence,
        )
        setup_end_minute = (
            start_minute_of_shoot_day + 5 * len(accepted_shots)
            if accepted_shots
            else end_minute_of_shoot_day
        )
        setup_entry = self.insert_timeline_entry(
            plan_id=plan_id,
            start_minute_of_shoot_day=start_minute_of_shoot_day,
            end_minute_of_shoot_day=setup_end_minute,
            title=None,
            entry_kind="shot_setup",
            shot_id=None,
            shot_setup_id=shot_setup_id,
            is_locked=is_locked,
            timeline_status="accepted",
        )
        for place_in_setup, shot in enumerate(accepted_shots):
            shot_start_minute = start_minute_of_shoot_day + 5 * place_in_setup
            existing_block = next(
                (
                    entry
                    for entry in self.entries
                    if entry.shot_id == shot.shot_id and entry.timeline_status != "removed"
                ),
                None,
            )
            if existing_block is None:
                self.insert_timeline_entry(
                    plan_id=plan_id,
                    start_minute_of_shoot_day=shot_start_minute,
                    end_minute_of_shoot_day=shot_start_minute + 5,
                    title=None,
                    entry_kind="shot",
                    shot_id=shot.shot_id,
                    shot_setup_id=None,
                    is_locked=False,
                    timeline_status="accepted",
                )
            else:
                self._change_entry(
                    plan_id=plan_id,
                    timeline_entry_id=existing_block.timeline_entry_id,
                    changes={
                        "start_minute_of_shoot_day": shot_start_minute,
                        "end_minute_of_shoot_day": shot_start_minute + 5,
                    },
                )
        return next(
            entry for entry in self.entries if entry.timeline_entry_id == setup_entry.timeline_entry_id
        )

    def update_timeline_entry(
        self, *, plan_id: UUID, timeline_entry_id: UUID, **fields: object
    ) -> TimelineEntry | None:
        """Write the editable fields of one block, or return None when the plan has no such block."""
        return self._change_entry(
            plan_id=plan_id, timeline_entry_id=timeline_entry_id, changes=dict(fields)
        )

    def set_timeline_entry_times(
        self, *, plan_id: UUID, time_changes: list[dict[str, object]]
    ) -> list[TimelineEntry]:
        """Move or resize every listed block, fit the setup blocks to their shots, and return the changed rows.

        Like the SQL, the setup block takes the earliest start and latest end
        of its shots. The rows returned are the requested blocks and the blocks the
        fit changed, in their final state.
        """
        changed_entry_ids: list[UUID] = []
        for time_change in time_changes:
            changed_entry = self._change_entry(
                plan_id=plan_id,
                timeline_entry_id=UUID(cast(str, time_change["timeline_entry_id"])),
                changes={
                    "start_minute_of_shoot_day": time_change["start_minute_of_shoot_day"],
                    "end_minute_of_shoot_day": time_change["end_minute_of_shoot_day"],
                },
            )
            if changed_entry is not None:
                changed_entry_ids.append(changed_entry.timeline_entry_id)
        changed_entry_ids.extend(self._fit_setup_blocks_to_shot_blocks(plan_id=plan_id))
        return [
            entry
            for entry in self.entries
            if entry.timeline_entry_id in set(changed_entry_ids)
        ]

    def set_timeline_entry_status(
        self, *, plan_id: UUID, timeline_entry_id: UUID, timeline_status: str
    ) -> TimelineEntry | None:
        """Change the status of one block, or return None."""
        return self._change_entry(
            plan_id=plan_id,
            timeline_entry_id=timeline_entry_id,
            changes={"timeline_status": timeline_status},
        )

    def _fit_setup_blocks_to_shot_blocks(self, *, plan_id: UUID) -> list[UUID]:
        """Apply the setup rule of the SQL and return the ids of the blocks it changed."""
        setup_id_by_shot_id = {shot.shot_id: shot.shot_setup_id for shot in self.shots}
        fitted_entry_ids: list[UUID] = []
        accepted_setup_blocks = [
            entry
            for entry in self.entries
            if entry.plan_id == plan_id
            and entry.entry_kind == "shot_setup"
            and entry.timeline_status == "accepted"
        ]
        for setup_block in accepted_setup_blocks:
            member_blocks = [
                entry
                for entry in self.entries
                if entry.plan_id == plan_id
                and entry.entry_kind == "shot"
                and entry.timeline_status != "removed"
                and setup_id_by_shot_id.get(cast(UUID, entry.shot_id)) == setup_block.shot_setup_id
            ]
            if not member_blocks:
                continue
            first_start_minute = min(block.start_minute_of_shoot_day for block in member_blocks)
            last_end_minute = max(block.end_minute_of_shoot_day for block in member_blocks)
            if (
                setup_block.start_minute_of_shoot_day != first_start_minute
                or setup_block.end_minute_of_shoot_day != last_end_minute
            ):
                self._change_entry(
                    plan_id=plan_id,
                    timeline_entry_id=setup_block.timeline_entry_id,
                    changes={
                        "start_minute_of_shoot_day": first_start_minute,
                        "end_minute_of_shoot_day": last_end_minute,
                    },
                )
                fitted_entry_ids.append(setup_block.timeline_entry_id)
        return fitted_entry_ids

    def _change_entry(
        self, *, plan_id: UUID, timeline_entry_id: UUID, changes: dict[str, object]
    ) -> TimelineEntry | None:
        """Apply the changes to the matching row of the plan, or return None."""
        for index, entry in enumerate(self.entries):
            if entry.plan_id == plan_id and entry.timeline_entry_id == timeline_entry_id:
                changed_entry = entry.model_copy(update=changes)
                self.entries[index] = changed_entry
                return changed_entry
        return None


@pytest.fixture(name="timeline_db")
def timeline_db_fixture() -> TimelineDb:
    """Return an empty fake database."""
    return TimelineDb()


@pytest.fixture(name="shot_list_service")
def shot_list_service_fixture() -> FixedShotListService:
    """Return the fixed shot and setup list."""
    return FixedShotListService()


@pytest.fixture(name="plan_service")
def plan_service_fixture() -> FixedWindowPlanService:
    """Return a plan whose shoot window is 16:00 to 19:00, so a test moves it only when it is about the window."""
    return FixedWindowPlanService(shoot_window=(time(hour=16), time(hour=19)))


@pytest.fixture(name="timeline_service")
def timeline_service_fixture(
    timeline_db: TimelineDb,
    shot_list_service: FixedShotListService,
    plan_service: FixedWindowPlanService,
) -> TimelineService:
    """Return the service over the fake database, the fixed shot list, and the fixed plan."""
    timeline_db.shots = shot_list_service.shots
    return TimelineService(
        db_service=cast(DbService, timeline_db),
        shot_service=cast(ShotService, shot_list_service),
        plan_service=cast(PlanService, plan_service),
    )


def _shot_block(
    *,
    shot_id: UUID,
    start_minute_of_shoot_day: int = 1020,
    end_minute_of_shoot_day: int | None = None,
) -> NewTimelineEntry:
    """Return a request that puts one shot on the schedule, with the end left to the service by default."""
    return NewTimelineEntry(
        entry_kind="shot",
        shot_id=shot_id,
        start_minute_of_shoot_day=start_minute_of_shoot_day,
        end_minute_of_shoot_day=end_minute_of_shoot_day,
    )


def _setup_block(
    *,
    shot_setup_id: UUID,
    start_minute_of_shoot_day: int = 1020,
    end_minute_of_shoot_day: int | None = None,
) -> NewTimelineEntry:
    """Return a request that puts one whole setup on the schedule."""
    return NewTimelineEntry(
        entry_kind="shot_setup",
        shot_setup_id=shot_setup_id,
        start_minute_of_shoot_day=start_minute_of_shoot_day,
        end_minute_of_shoot_day=end_minute_of_shoot_day,
    )


def _activity_block(
    *,
    title: str = "Arrive and scout",
    start_minute_of_shoot_day: int = 960,
    end_minute_of_shoot_day: int | None = 990,
) -> NewTimelineEntry:
    """Return a request that adds an arrive activity."""
    return NewTimelineEntry(
        entry_kind="arrive",
        title=title,
        start_minute_of_shoot_day=start_minute_of_shoot_day,
        end_minute_of_shoot_day=end_minute_of_shoot_day,
    )


def _suggestion(
    *,
    entry_kind: str = "arrive",
    title: str | None = "Arrive and scout",
    starts_at_local: time = time(hour=17),
    ends_at_local: time = time(hour=17, minute=30),
    shot_title: str | None = None,
    shot_setup_name: str | None = None,
) -> TimelineSuggestion:
    """Return a suggestion of a block, an arrive activity by default."""
    return TimelineSuggestion.model_validate(
        {
            "entry_kind": entry_kind,
            "title": title,
            "starts_at_local": starts_at_local,
            "ends_at_local": ends_at_local,
            "shot_title": shot_title,
            "shot_setup_name": shot_setup_name,
            "reason": "The light gets good at 18:00.",
        }
    )


def test_a_shot_dropped_without_an_end_is_five_minutes_long(
    timeline_service: TimelineService,
) -> None:
    """A shot has no estimate of its own, so a new shot block is 5 minutes and the person stretches it."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID, start_minute_of_shoot_day=1020),
    )

    assert stored_entry.start_minute_of_shoot_day == 1020
    assert stored_entry.end_minute_of_shoot_day == 1025
    assert stored_entry.timeline_status == "accepted"
    assert stored_entry.entry_kind == "shot"
    assert stored_entry.shot_id == SKYLINE_SHOT_ID
    assert stored_entry.title is None


def test_an_activity_without_an_end_is_thirty_minutes_long(
    timeline_service: TimelineService,
) -> None:
    """With nothing to go on, an activity is 30 minutes long, and the person resizes it."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_activity_block(start_minute_of_shoot_day=1100, end_minute_of_shoot_day=None),
    )

    assert stored_entry.end_minute_of_shoot_day == 1130


def test_an_end_sent_with_the_block_wins_over_the_default_length(
    timeline_service: TimelineService,
) -> None:
    """The person dragged the block to a length, so the default length does not apply."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_shot_block(
            shot_id=SKYLINE_SHOT_ID,
            start_minute_of_shoot_day=1020,
            end_minute_of_shoot_day=1060,
        ),
    )

    assert stored_entry.end_minute_of_shoot_day == 1060


def test_dropping_a_setup_brings_a_five_minute_block_for_each_of_its_shots_in_order(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """The shots follow the setup: one after another from the drop, and the setup is as long as they are."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_setup_block(shot_setup_id=NATURAL_LIGHT_SETUP_ID, start_minute_of_shoot_day=1020),
    )

    shot_blocks = [entry for entry in timeline_db.entries if entry.entry_kind == "shot"]
    assert stored_entry.entry_kind == "shot_setup"
    assert stored_entry.shot_setup_id == NATURAL_LIGHT_SETUP_ID
    assert (stored_entry.start_minute_of_shoot_day, stored_entry.end_minute_of_shoot_day) == (1020, 1030)
    assert [(block.shot_id, block.start_minute_of_shoot_day, block.end_minute_of_shoot_day) for block in shot_blocks] == [
        (SKYLINE_SHOT_ID, 1020, 1025),
        (PIER_SHOT_ID, 1025, 1030),
    ]
    assert all(block.timeline_status == "accepted" for block in shot_blocks)
    assert timeline_db.called_function_names.count("insert_shot_setup_timeline_entry") == 1


def test_the_end_sent_with_a_setup_that_has_shots_is_ignored(
    timeline_service: TimelineService,
) -> None:
    """A setup block is exactly its shots, so a longer end from the screen does not stretch it."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_setup_block(
            shot_setup_id=BACKLIT_SETUP_ID,
            start_minute_of_shoot_day=1100,
            end_minute_of_shoot_day=1200,
        ),
    )

    assert stored_entry.end_minute_of_shoot_day - stored_entry.start_minute_of_shoot_day == 5


def test_a_shot_that_already_has_its_own_block_moves_into_the_dropped_setup(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """A shot has one block: dropping its setup retimes that block instead of adding a second one."""
    timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_shot_block(shot_id=PIER_SHOT_ID, start_minute_of_shoot_day=1500),
    )

    timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_setup_block(shot_setup_id=NATURAL_LIGHT_SETUP_ID, start_minute_of_shoot_day=1020),
    )

    pier_blocks = [entry for entry in timeline_db.entries if entry.shot_id == PIER_SHOT_ID]
    assert len(pier_blocks) == 1
    assert (pier_blocks[0].start_minute_of_shoot_day, pier_blocks[0].end_minute_of_shoot_day) == (1025, 1030)


def test_a_setup_whose_shots_would_run_past_the_end_of_the_schedule_is_refused(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """Two shots of 5 minutes need 10 minutes, and a drop at minute 2875 leaves only 5."""
    with pytest.raises(TimelineRejected, match="shots of that setup would end after the schedule ends"):
        timeline_service.add_timeline_entry(
            plan_id=PLAN_ID,
            new_entry=_setup_block(shot_setup_id=NATURAL_LIGHT_SETUP_ID, start_minute_of_shoot_day=2875),
        )

    assert timeline_db.entries == []


def test_a_setup_with_no_shots_is_one_thirty_minute_block(
    timeline_service: TimelineService,
    timeline_db: TimelineDb,
    shot_list_service: FixedShotListService,
) -> None:
    """With nothing to lay out, the setup block keeps the usual 30 minutes and has no shot blocks."""
    shot_list_service.shots = [
        shot for shot in shot_list_service.shots if shot.shot_setup_id != BACKLIT_SETUP_ID
    ]
    timeline_db.shots = shot_list_service.shots

    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_setup_block(shot_setup_id=BACKLIT_SETUP_ID)
    )

    assert stored_entry.end_minute_of_shoot_day - stored_entry.start_minute_of_shoot_day == 30
    assert len(timeline_db.entries) == 1


def test_a_suggested_shot_of_the_setup_gets_no_block_when_the_setup_is_dropped(
    timeline_service: TimelineService,
    timeline_db: TimelineDb,
    shot_list_service: FixedShotListService,
) -> None:
    """Claude's suggestions are not on the shot list yet, so they are not timed."""
    shot_list_service.shots.append(
        build_shot_row(
            plan_id=PLAN_ID,
            title="Idea from Claude",
            shot_setup_id=BACKLIT_SETUP_ID,
            shot_status="suggested",
            sequence=2,
        )
    )

    timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_setup_block(shot_setup_id=BACKLIT_SETUP_ID)
    )

    assert len([entry for entry in timeline_db.entries if entry.entry_kind == "shot"]) == 1


def test_a_block_for_a_shot_or_setup_of_another_plan_is_refused(
    timeline_service: TimelineService,
) -> None:
    """A block that pointed at another plan's shot would show that shot on this plan's day."""
    with pytest.raises(TimelineRejected, match="shot is not on this plan"):
        timeline_service.add_timeline_entry(
            plan_id=PLAN_ID, new_entry=_shot_block(shot_id=OTHER_PLAN_SHOT_ID)
        )
    with pytest.raises(TimelineRejected, match="setup is not on this plan"):
        timeline_service.add_timeline_entry(
            plan_id=PLAN_ID, new_entry=_setup_block(shot_setup_id=OTHER_PLAN_SETUP_ID)
        )


def test_a_shot_cannot_be_on_the_schedule_twice(timeline_service: TimelineService) -> None:
    """The Shot List shows one scheduled time per shot, so a second active block is refused."""
    timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )

    with pytest.raises(TimelineRejected, match="already on the schedule"):
        timeline_service.add_timeline_entry(
            plan_id=PLAN_ID,
            new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID, start_minute_of_shoot_day=1200),
        )


def test_a_setup_cannot_be_on_the_schedule_twice(timeline_service: TimelineService) -> None:
    """The same rule holds for a whole setup."""
    timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_setup_block(shot_setup_id=NATURAL_LIGHT_SETUP_ID)
    )

    with pytest.raises(TimelineRejected, match="already on the schedule"):
        timeline_service.add_timeline_entry(
            plan_id=PLAN_ID,
            new_entry=_setup_block(
                shot_setup_id=NATURAL_LIGHT_SETUP_ID, start_minute_of_shoot_day=1200
            ),
        )


def test_a_shot_may_be_scheduled_again_after_its_block_was_unscheduled(
    timeline_service: TimelineService,
) -> None:
    """An unscheduled block does not count, so the person can place the shot somewhere else."""
    first_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )
    timeline_service.set_timeline_entry_status(
        plan_id=PLAN_ID,
        timeline_entry_id=first_entry.timeline_entry_id,
        timeline_status="removed",
    )

    second_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID, start_minute_of_shoot_day=1200),
    )

    assert second_entry.timeline_status == "accepted"


def test_a_block_that_would_end_after_the_schedule_ends_is_refused(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """The schedule stops 2880 minutes after midnight on the shoot date."""
    with pytest.raises(TimelineRejected, match="after the schedule ends"):
        timeline_service.add_timeline_entry(
            plan_id=PLAN_ID,
            new_entry=_shot_block(
                shot_id=SKYLINE_SHOT_ID, start_minute_of_shoot_day=2878
            ),
        )

    assert timeline_db.entries == []


def test_a_block_that_ends_before_it_starts_is_rejected_by_the_model() -> None:
    """The route answers 422 for it, before the service runs."""
    with pytest.raises(ValueError, match="must end after it starts"):
        _activity_block(start_minute_of_shoot_day=1000, end_minute_of_shoot_day=990)


def test_a_block_whose_ids_do_not_fit_its_kind_is_rejected_by_the_model() -> None:
    """A shot block needs a shot, a setup block needs a setup, and an activity needs a title."""
    with pytest.raises(ValueError, match="needs a shot_id"):
        NewTimelineEntry(entry_kind="shot", start_minute_of_shoot_day=1020)
    with pytest.raises(ValueError, match="needs a shot_setup_id"):
        NewTimelineEntry(entry_kind="shot_setup", start_minute_of_shoot_day=1020)
    with pytest.raises(ValueError, match="needs a title"):
        NewTimelineEntry(entry_kind="travel", start_minute_of_shoot_day=1020)


@pytest.mark.parametrize("bad_minute", [2885, -5])
def test_a_time_outside_the_schedule_is_rejected_by_the_model(bad_minute: int) -> None:
    """The schedule is two days long."""
    with pytest.raises(ValueError):
        _activity_block(start_minute_of_shoot_day=bad_minute, end_minute_of_shoot_day=None)


@pytest.mark.parametrize("odd_minute", [1022, 1033])
def test_a_time_that_is_not_a_multiple_of_five_is_accepted(odd_minute: int) -> None:
    """Shots follow each other, so a block can start on any whole minute."""
    new_entry = _activity_block(start_minute_of_shoot_day=odd_minute, end_minute_of_shoot_day=odd_minute + 7)

    assert new_entry.start_minute_of_shoot_day == odd_minute


def test_an_edit_changes_only_the_fields_that_were_sent(
    timeline_service: TimelineService,
) -> None:
    """Sending only the title keeps the times, the kind, and the lock."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_activity_block(title="Arrive and scout")
    )

    edited_entry = timeline_service.update_timeline_entry(
        plan_id=PLAN_ID,
        timeline_entry_id=stored_entry.timeline_entry_id,
        entry_update=TimelineEntryUpdate(title="Arrive and walk the pier"),
    )

    assert edited_entry.title == "Arrive and walk the pier"
    assert edited_entry.start_minute_of_shoot_day == stored_entry.start_minute_of_shoot_day
    assert edited_entry.end_minute_of_shoot_day == stored_entry.end_minute_of_shoot_day
    assert edited_entry.entry_kind == "arrive"
    assert edited_entry.is_locked is False


def test_an_activity_edit_may_change_its_kind_and_lock_it(
    timeline_service: TimelineService,
) -> None:
    """A lock makes the block an anchor, and an activity may become another activity."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_activity_block()
    )

    edited_entry = timeline_service.update_timeline_entry(
        plan_id=PLAN_ID,
        timeline_entry_id=stored_entry.timeline_entry_id,
        entry_update=TimelineEntryUpdate(entry_kind="travel", is_locked=True),
    )

    assert edited_entry.entry_kind == "travel"
    assert edited_entry.is_locked is True


def test_an_edit_sending_only_the_end_is_checked_against_the_stored_start(
    timeline_service: TimelineService,
) -> None:
    """The stored start is 16:00, so an end of 15:40 would end before the block starts."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_activity_block()
    )

    with pytest.raises(TimelineRejected, match="must end after it starts"):
        timeline_service.update_timeline_entry(
            plan_id=PLAN_ID,
            timeline_entry_id=stored_entry.timeline_entry_id,
            entry_update=TimelineEntryUpdate(end_minute_of_shoot_day=940),
        )
    with pytest.raises(TimelineRejected, match="must end after it starts"):
        timeline_service.update_timeline_entry(
            plan_id=PLAN_ID,
            timeline_entry_id=stored_entry.timeline_entry_id,
            entry_update=TimelineEntryUpdate(start_minute_of_shoot_day=1000),
        )


def test_an_edit_cannot_clear_a_field_that_a_block_needs(
    timeline_service: TimelineService,
) -> None:
    """Sending the lock or the title as null would leave the block unusable."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_activity_block()
    )

    for field_name in ("title", "is_locked", "start_minute_of_shoot_day", "entry_kind"):
        with pytest.raises(TimelineRejected, match="needs a"):
            timeline_service.update_timeline_entry(
                plan_id=PLAN_ID,
                timeline_entry_id=stored_entry.timeline_entry_id,
                entry_update=TimelineEntryUpdate.model_validate({field_name: None}),
            )


def test_a_shot_block_cannot_be_renamed_or_given_another_kind(
    timeline_service: TimelineService,
) -> None:
    """A shot block shows the shot's own title, so the schedule has no name of its own to edit."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )

    with pytest.raises(TimelineRejected, match="cannot be renamed"):
        timeline_service.update_timeline_entry(
            plan_id=PLAN_ID,
            timeline_entry_id=stored_entry.timeline_entry_id,
            entry_update=TimelineEntryUpdate(title="My own name"),
        )
    with pytest.raises(TimelineRejected, match="cannot be renamed"):
        timeline_service.update_timeline_entry(
            plan_id=PLAN_ID,
            timeline_entry_id=stored_entry.timeline_entry_id,
            entry_update=TimelineEntryUpdate(entry_kind="other"),
        )


def test_a_time_edit_leaves_the_creative_setup_of_the_shot_alone(
    timeline_service: TimelineService,
    shot_list_service: FixedShotListService,
) -> None:
    """Moving a block in time changes only its times, never the shot's setup in the Shot List."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )
    setup_before = next(
        shot.shot_setup_id for shot in shot_list_service.shots if shot.shot_id == SKYLINE_SHOT_ID
    )

    moved_entry = timeline_service.update_timeline_entry(
        plan_id=PLAN_ID,
        timeline_entry_id=stored_entry.timeline_entry_id,
        entry_update=TimelineEntryUpdate(
            start_minute_of_shoot_day=1100, end_minute_of_shoot_day=1130
        ),
    )

    setup_after = next(
        shot.shot_setup_id for shot in shot_list_service.shots if shot.shot_id == SKYLINE_SHOT_ID
    )
    assert moved_entry.start_minute_of_shoot_day == 1100
    assert moved_entry.end_minute_of_shoot_day == 1130
    assert setup_before == setup_after == NATURAL_LIGHT_SETUP_ID
    assert moved_entry.shot_setup_id is None


def test_a_block_of_another_plan_is_reported_as_missing(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """A block id from plan A in plan B's URL changes nothing."""
    other_plans_entry = build_timeline_entry_row(plan_id=OTHER_PLAN_ID)
    timeline_db.entries.append(other_plans_entry)

    with pytest.raises(TimelineEntryNotFound):
        timeline_service.update_timeline_entry(
            plan_id=PLAN_ID,
            timeline_entry_id=other_plans_entry.timeline_entry_id,
            entry_update=TimelineEntryUpdate(title="Hijacked"),
        )
    with pytest.raises(TimelineEntryNotFound):
        timeline_service.set_timeline_entry_status(
            plan_id=PLAN_ID,
            timeline_entry_id=other_plans_entry.timeline_entry_id,
            timeline_status="removed",
        )


def test_the_shoot_day_list_leaves_removed_blocks_out_and_is_in_clock_order(
    timeline_service: TimelineService,
) -> None:
    """The chart loads the blocks earliest first, and unscheduled blocks stay hidden."""
    late_activity = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_activity_block(
            title="Pack up", start_minute_of_shoot_day=1200, end_minute_of_shoot_day=1230
        ),
    )
    early_activity = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_activity_block(title="Arrive")
    )
    shot_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )
    dropped_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_activity_block(
            title="Dropped", start_minute_of_shoot_day=1300, end_minute_of_shoot_day=1330
        ),
    )
    timeline_service.set_timeline_entry_status(
        plan_id=PLAN_ID,
        timeline_entry_id=dropped_entry.timeline_entry_id,
        timeline_status="removed",
    )

    shoot_day = timeline_service.list_timeline(plan_id=PLAN_ID)

    assert [entry.timeline_entry_id for entry in shoot_day.entries] == [
        early_activity.timeline_entry_id,
        shot_entry.timeline_entry_id,
        late_activity.timeline_entry_id,
    ]


def test_unscheduling_a_block_keeps_the_shot_on_the_shot_list(
    timeline_service: TimelineService, shot_list_service: FixedShotListService
) -> None:
    """Removing a block removes the allocation only, never the creative shot."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )

    unscheduled_entry = timeline_service.set_timeline_entry_status(
        plan_id=PLAN_ID,
        timeline_entry_id=stored_entry.timeline_entry_id,
        timeline_status="removed",
    )

    assert unscheduled_entry.timeline_status == "removed"
    assert timeline_service.list_timeline_entries(plan_id=PLAN_ID) == []
    assert SKYLINE_SHOT_ID in [shot.shot_id for shot in shot_list_service.shots]


def test_a_removed_block_comes_back_when_its_shot_is_not_scheduled_elsewhere(
    timeline_service: TimelineService,
) -> None:
    """Accepting an unscheduled block again is fine when nothing else holds its shot."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )
    timeline_service.set_timeline_entry_status(
        plan_id=PLAN_ID,
        timeline_entry_id=stored_entry.timeline_entry_id,
        timeline_status="removed",
    )

    restored_entry = timeline_service.set_timeline_entry_status(
        plan_id=PLAN_ID,
        timeline_entry_id=stored_entry.timeline_entry_id,
        timeline_status="accepted",
    )

    assert restored_entry.timeline_status == "accepted"


def test_a_removed_block_cannot_come_back_when_its_shot_is_scheduled_elsewhere(
    timeline_service: TimelineService,
) -> None:
    """Two active blocks for one shot would break the one-time-per-shot rule."""
    first_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )
    timeline_service.set_timeline_entry_status(
        plan_id=PLAN_ID,
        timeline_entry_id=first_entry.timeline_entry_id,
        timeline_status="removed",
    )
    timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID, start_minute_of_shoot_day=1200),
    )

    with pytest.raises(TimelineRejected, match="already on the schedule"):
        timeline_service.set_timeline_entry_status(
            plan_id=PLAN_ID,
            timeline_entry_id=first_entry.timeline_entry_id,
            timeline_status="accepted",
        )


def test_a_removed_block_cannot_come_back_when_its_shot_left_the_shot_list(
    timeline_service: TimelineService, shot_list_service: FixedShotListService
) -> None:
    """A block of a shot the person removed would schedule a shot that is not on the list."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )
    timeline_service.set_timeline_entry_status(
        plan_id=PLAN_ID,
        timeline_entry_id=stored_entry.timeline_entry_id,
        timeline_status="removed",
    )
    shot_list_service.shots = [
        shot for shot in shot_list_service.shots if shot.shot_id != SKYLINE_SHOT_ID
    ]

    with pytest.raises(TimelineRejected, match="shot is not on this plan"):
        timeline_service.set_timeline_entry_status(
            plan_id=PLAN_ID,
            timeline_entry_id=stored_entry.timeline_entry_id,
            timeline_status="accepted",
        )


def test_a_batch_of_time_changes_is_one_database_call_and_moves_the_times(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """A ripple or an Undo sends every block together, so it is applied in one statement."""
    first_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )
    second_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_shot_block(shot_id=PIER_SHOT_ID, start_minute_of_shoot_day=1100),
    )
    timeline_db.called_function_names.clear()

    changed_entries = timeline_service.set_entry_times(
        plan_id=PLAN_ID,
        time_changes=TimelineTimeChanges(
            changes=[
                TimelineTimeChange(
                    timeline_entry_id=first_entry.timeline_entry_id,
                    start_minute_of_shoot_day=1050,
                    end_minute_of_shoot_day=1075,
                ),
                TimelineTimeChange(
                    timeline_entry_id=second_entry.timeline_entry_id,
                    start_minute_of_shoot_day=1130,
                    end_minute_of_shoot_day=1140,
                ),
            ]
        ),
    )

    assert timeline_db.called_function_names.count("set_timeline_entry_times") == 1
    changed_by_id = {entry.timeline_entry_id: entry for entry in changed_entries}
    assert changed_by_id[first_entry.timeline_entry_id].start_minute_of_shoot_day == 1050
    assert changed_by_id[second_entry.timeline_entry_id].start_minute_of_shoot_day == 1130
    assert changed_by_id[second_entry.timeline_entry_id].end_minute_of_shoot_day == 1140


def _drop_natural_light_setup(*, timeline_service: TimelineService) -> tuple[TimelineEntry, TimelineEntry, TimelineEntry]:
    """Drop the two-shot setup at 17:00 and return the setup block and its two shot blocks."""
    setup_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_setup_block(shot_setup_id=NATURAL_LIGHT_SETUP_ID, start_minute_of_shoot_day=1020),
    )
    shot_entries = {
        entry.shot_id: entry
        for entry in timeline_service.list_timeline_entries(plan_id=PLAN_ID)
        if entry.entry_kind == "shot"
    }
    return setup_entry, shot_entries[SKYLINE_SHOT_ID], shot_entries[PIER_SHOT_ID]


def _time_change(*, entry: TimelineEntry, start_minute: int, end_minute: int) -> TimelineTimeChange:
    """Return a change that gives the block new times."""
    return TimelineTimeChange(
        timeline_entry_id=entry.timeline_entry_id,
        start_minute_of_shoot_day=start_minute,
        end_minute_of_shoot_day=end_minute,
    )


def test_stretching_a_shot_grows_its_setup_block_in_the_same_call(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """The setup is exactly its shots, so a longer last shot makes a longer setup, and the answer says so."""
    setup_entry, _, pier_entry = _drop_natural_light_setup(timeline_service=timeline_service)
    timeline_db.called_function_names.clear()

    changed_entries = timeline_service.set_entry_times(
        plan_id=PLAN_ID,
        time_changes=TimelineTimeChanges(
            changes=[_time_change(entry=pier_entry, start_minute=1025, end_minute=1042)]
        ),
    )

    changed_by_id = {entry.timeline_entry_id: entry for entry in changed_entries}
    assert changed_by_id[setup_entry.timeline_entry_id].end_minute_of_shoot_day == 1042
    assert changed_by_id[setup_entry.timeline_entry_id].start_minute_of_shoot_day == 1020
    assert changed_by_id[pier_entry.timeline_entry_id].end_minute_of_shoot_day == 1042
    assert timeline_db.called_function_names == ["list_timeline_entries", "set_timeline_entry_times"]


def test_shortening_the_last_shot_shrinks_its_setup_block(
    timeline_service: TimelineService,
) -> None:
    """Stretching and then undoing it returns the setup to the span of its shots."""
    setup_entry, _, pier_entry = _drop_natural_light_setup(timeline_service=timeline_service)
    timeline_service.set_entry_times(
        plan_id=PLAN_ID,
        time_changes=TimelineTimeChanges(
            changes=[_time_change(entry=pier_entry, start_minute=1025, end_minute=1042)]
        ),
    )

    changed_entries = timeline_service.set_entry_times(
        plan_id=PLAN_ID,
        time_changes=TimelineTimeChanges(
            changes=[_time_change(entry=pier_entry, start_minute=1025, end_minute=1027)]
        ),
    )

    changed_by_id = {entry.timeline_entry_id: entry for entry in changed_entries}
    assert changed_by_id[setup_entry.timeline_entry_id].end_minute_of_shoot_day == 1027


def test_dragging_a_shot_before_the_setup_start_moves_the_setup_start_with_it(
    timeline_service: TimelineService,
) -> None:
    """The setup begins where its earliest shot begins."""
    setup_entry, skyline_entry, _ = _drop_natural_light_setup(timeline_service=timeline_service)

    changed_entries = timeline_service.set_entry_times(
        plan_id=PLAN_ID,
        time_changes=TimelineTimeChanges(
            changes=[_time_change(entry=skyline_entry, start_minute=1010, end_minute=1020)]
        ),
    )

    changed_by_id = {entry.timeline_entry_id: entry for entry in changed_entries}
    assert changed_by_id[setup_entry.timeline_entry_id].start_minute_of_shoot_day == 1010


def test_a_setup_block_sent_alone_snaps_back_to_where_its_shots_are(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """The screen moves a setup together with its shots, so a setup sent alone is put back by the fit."""
    setup_entry, _, _ = _drop_natural_light_setup(timeline_service=timeline_service)

    timeline_service.set_entry_times(
        plan_id=PLAN_ID,
        time_changes=TimelineTimeChanges(
            changes=[_time_change(entry=setup_entry, start_minute=1200, end_minute=1260)]
        ),
    )

    stored_setup_entry = next(
        entry for entry in timeline_db.entries if entry.timeline_entry_id == setup_entry.timeline_entry_id
    )
    assert (stored_setup_entry.start_minute_of_shoot_day, stored_setup_entry.end_minute_of_shoot_day) == (1020, 1030)


def test_a_shot_block_of_a_scheduled_setup_cannot_be_unscheduled_alone(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """The setup block is exactly its shots, so one shot cannot leave while the setup stays."""
    _, skyline_entry, _ = _drop_natural_light_setup(timeline_service=timeline_service)
    timeline_db.called_function_names.clear()

    with pytest.raises(TimelineRejected, match="Take the whole setup off the schedule"):
        timeline_service.set_timeline_entry_status(
            plan_id=PLAN_ID,
            timeline_entry_id=skyline_entry.timeline_entry_id,
            timeline_status="removed",
        )

    assert "set_timeline_entry_status" not in timeline_db.called_function_names
    stored_skyline_entry = next(
        entry for entry in timeline_db.entries if entry.timeline_entry_id == skyline_entry.timeline_entry_id
    )
    assert stored_skyline_entry.timeline_status == "accepted"


def test_the_whole_setup_can_be_unscheduled_in_one_call_and_the_database_takes_its_shots_along(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """Removing the setup block is allowed. The stored function marks the shots' blocks removed with it."""
    setup_entry, _, _ = _drop_natural_light_setup(timeline_service=timeline_service)
    timeline_db.called_function_names.clear()

    removed_entry = timeline_service.set_timeline_entry_status(
        plan_id=PLAN_ID,
        timeline_entry_id=setup_entry.timeline_entry_id,
        timeline_status="removed",
    )

    assert removed_entry.timeline_status == "removed"
    assert timeline_db.called_function_names.count("set_timeline_entry_status") == 1


def test_a_shot_of_an_unscheduled_setup_can_still_be_unscheduled_alone(
    timeline_service: TimelineService,
) -> None:
    """Only a setup that is on the schedule ties its shots together."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )

    removed_entry = timeline_service.set_timeline_entry_status(
        plan_id=PLAN_ID,
        timeline_entry_id=stored_entry.timeline_entry_id,
        timeline_status="removed",
    )

    assert removed_entry.timeline_status == "removed"


def test_a_suggested_shot_block_of_a_scheduled_setup_can_still_be_dismissed(
    timeline_service: TimelineService,
    timeline_db: TimelineDb,
    shot_list_service: FixedShotListService,
) -> None:
    """Only an accepted shot block is part of the setup, so an old suggestion can be dismissed."""
    setup_entry, _, _ = _drop_natural_light_setup(timeline_service=timeline_service)
    extra_shot = build_shot_row(
        plan_id=PLAN_ID, title="Extra", shot_setup_id=NATURAL_LIGHT_SETUP_ID, sequence=3
    )
    shot_list_service.shots.append(extra_shot)
    suggested_entry = timeline_db.insert_timeline_entry(
        plan_id=PLAN_ID,
        start_minute_of_shoot_day=1200,
        end_minute_of_shoot_day=1205,
        title=None,
        entry_kind="shot",
        shot_id=extra_shot.shot_id,
        shot_setup_id=None,
        is_locked=False,
        timeline_status="suggested",
    )

    dismissed_entry = timeline_service.set_timeline_entry_status(
        plan_id=PLAN_ID,
        timeline_entry_id=suggested_entry.timeline_entry_id,
        timeline_status="removed",
    )

    assert dismissed_entry.timeline_status == "removed"


def test_a_batch_that_names_one_block_twice_is_refused_before_any_write(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """Two changes for one block would leave its final time up to the order of the rows."""
    stored_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_activity_block()
    )
    timeline_db.called_function_names.clear()
    repeated_change = TimelineTimeChange(
        timeline_entry_id=stored_entry.timeline_entry_id,
        start_minute_of_shoot_day=1000,
        end_minute_of_shoot_day=1030,
    )

    with pytest.raises(TimelineRejected, match="only appear once"):
        timeline_service.set_entry_times(
            plan_id=PLAN_ID,
            time_changes=TimelineTimeChanges(changes=[repeated_change, repeated_change]),
        )

    assert "set_timeline_entry_times" not in timeline_db.called_function_names


def test_a_batch_naming_a_block_of_another_plan_changes_nothing(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """Every id in the batch must belong to the plan in the URL, or nothing is written."""
    other_plans_entry = build_timeline_entry_row(plan_id=OTHER_PLAN_ID)
    timeline_db.entries.append(other_plans_entry)
    timeline_db.called_function_names.clear()

    with pytest.raises(TimelineEntryNotFound):
        timeline_service.set_entry_times(
            plan_id=PLAN_ID,
            time_changes=TimelineTimeChanges(
                changes=[
                    TimelineTimeChange(
                        timeline_entry_id=other_plans_entry.timeline_entry_id,
                        start_minute_of_shoot_day=1000,
                        end_minute_of_shoot_day=1030,
                    )
                ]
            ),
        )

    assert "set_timeline_entry_times" not in timeline_db.called_function_names


def test_a_time_change_that_ends_before_it_starts_is_rejected_by_the_model() -> None:
    """The route answers 422 for it, so a bad batch never reaches the service."""
    with pytest.raises(ValueError, match="must end after it starts"):
        TimelineTimeChange(
            timeline_entry_id=uuid4(),
            start_minute_of_shoot_day=1050,
            end_minute_of_shoot_day=1050,
        )


def test_a_suggestion_becomes_minutes_of_the_shoot_day_and_is_stored_as_suggested(
    timeline_service: TimelineService,
) -> None:
    """Claude writes 17:00 to 17:30, and the stored block counts minutes from midnight on the shoot date."""
    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID, suggestions=[_suggestion()]
    )

    stored_entry = outcome.stored_entries[0]
    assert stored_entry.timeline_status == "suggested"
    assert (stored_entry.start_minute_of_shoot_day, stored_entry.end_minute_of_shoot_day) == (1020, 1050)
    assert stored_entry.title == "Arrive and scout"
    assert outcome.stored_descriptions == ["Arrive and scout (17:00-17:30, location Production)"]
    assert outcome.skipped_reasons == []


def test_a_time_after_midnight_on_a_night_shoot_is_read_as_the_next_morning(
    timeline_service: TimelineService, plan_service: FixedWindowPlanService
) -> None:
    """With a 23:00 to 01:00 window, 00:30 is minute 1470 of the shoot day and not minute 30."""
    plan_service.shoot_window = (time(hour=23), time(hour=1))

    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(
                title="Star trails",
                starts_at_local=time(hour=0, minute=30),
                ends_at_local=time(hour=1),
            ),
            _suggestion(
                title="Blue hour",
                starts_at_local=time(hour=23, minute=15),
                ends_at_local=time(hour=23, minute=45),
            ),
        ],
    )

    after_midnight_entry, before_midnight_entry = outcome.stored_entries
    assert (after_midnight_entry.start_minute_of_shoot_day, after_midnight_entry.end_minute_of_shoot_day) == (1470, 1500)
    assert (before_midnight_entry.start_minute_of_shoot_day, before_midnight_entry.end_minute_of_shoot_day) == (1395, 1425)
    assert outcome.stored_descriptions[0] == "Star trails (00:30-01:00, location Production)"


def test_a_suggestion_on_a_plan_without_a_confirmed_window_is_read_on_the_shoot_date(
    timeline_service: TimelineService, plan_service: FixedWindowPlanService
) -> None:
    """With no window there is nothing to compare against, so 17:00 is minute 1020."""
    plan_service.shoot_window = None

    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID, suggestions=[_suggestion()]
    )

    assert outcome.stored_entries[0].start_minute_of_shoot_day == 1020


def test_a_suggestion_that_ends_at_or_before_it_starts_is_skipped_with_a_reason(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """Claude is told why, so it does not send the same mistake again."""
    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(
                title="Backwards",
                starts_at_local=time(hour=18),
                ends_at_local=time(hour=17, minute=30),
            )
        ],
    )

    assert outcome.stored_entries == []
    assert "Backwards ends at or before it starts" in outcome.skipped_reasons[0]
    assert timeline_db.entries == []


def test_a_suggestion_naming_an_unknown_shot_or_setup_is_skipped_with_a_reason(
    timeline_service: TimelineService,
) -> None:
    """A shot block without a shot is meaningless, so it is skipped and not stored without the link."""
    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(entry_kind="shot", title=None, shot_title="Not a real shot"),
            _suggestion(
                entry_kind="shot_setup", title=None, shot_setup_name="Not a real setup"
            ),
        ],
    )

    assert outcome.stored_entries == []
    assert "Not a real shot is not on the plan's shot list" in outcome.skipped_reasons[0]
    assert "Not a real setup is not a setup on the plan" in outcome.skipped_reasons[1]


def test_a_suggestion_for_a_shot_in_no_setup_is_linked_by_title_and_has_no_location(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """Claude names the shot and the service finds the row, ignoring case and punctuation."""
    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[_suggestion(entry_kind="shot", title=None, shot_title="LOOSE idea.")],
    )

    stored_entry = outcome.stored_entries[0]
    assert stored_entry.shot_id == LOOSE_SHOT_ID
    assert stored_entry.title is None
    assert outcome.stored_descriptions[0].endswith("location no location)")


def test_a_suggestion_for_a_shot_that_belongs_to_a_setup_is_skipped_and_names_the_setup(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """A setup's shots are timed through the setup, so Claude is told to suggest the setup block."""
    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(entry_kind="shot", title=None, shot_title="Skyline from the pier")
        ],
    )

    assert outcome.stored_entries == []
    assert "timed through that setup" in outcome.skipped_reasons[0]
    assert "Suggest the setup Natural light" in outcome.skipped_reasons[0]
    assert timeline_db.entries == []


def test_a_setup_suggestion_is_linked_by_name_and_creates_no_shot_blocks(
    timeline_service: TimelineService, timeline_db: TimelineDb
) -> None:
    """A suggested setup block does not invent a time for each of its shots."""
    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(
                entry_kind="shot_setup", title=None, shot_setup_name="natural light"
            )
        ],
    )

    assert outcome.stored_entries[0].shot_setup_id == NATURAL_LIGHT_SETUP_ID
    assert len(timeline_db.entries) == 1


def test_a_suggested_setup_block_ends_where_its_shots_end_and_not_where_claude_said(
    timeline_service: TimelineService,
) -> None:
    """Claude writes a three hour studio block around two shots, and the stored block is 10 minutes.

    Accepting a setup block rebuilds it from its shots, 5 minutes each. A
    suggestion that kept Claude's three hours would show one length and then
    shrink when the person pressed Accept.
    """
    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(
                entry_kind="shot_setup",
                title=None,
                shot_setup_name="Natural light",
                starts_at_local=time(hour=17),
                ends_at_local=time(hour=20),
            )
        ],
    )

    stored_entry = outcome.stored_entries[0]
    assert (stored_entry.start_minute_of_shoot_day, stored_entry.end_minute_of_shoot_day) == (1020, 1030)
    assert outcome.stored_descriptions == ["Natural light (17:00-17:10, location Rooftop)"]


def test_a_shot_that_is_already_scheduled_or_was_unscheduled_by_the_person_is_not_suggested(
    timeline_service: TimelineService,
) -> None:
    """An active block is a repeat, and a removed one must not be offered again."""
    scheduled_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=LOOSE_SHOT_ID)
    )
    first_outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[_suggestion(entry_kind="shot", title=None, shot_title="Loose idea")],
    )
    timeline_service.set_timeline_entry_status(
        plan_id=PLAN_ID,
        timeline_entry_id=scheduled_entry.timeline_entry_id,
        timeline_status="removed",
    )
    second_outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[_suggestion(entry_kind="shot", title=None, shot_title="Loose idea")],
    )

    assert first_outcome.stored_entries == []
    assert "already on the schedule" in first_outcome.skipped_reasons[0]
    assert second_outcome.stored_entries == []
    assert "removed by the person" in second_outcome.skipped_reasons[0]


def test_the_same_activity_is_not_suggested_twice_even_at_another_start(
    timeline_service: TimelineService,
) -> None:
    """A second "Travel to the pier" is the same activity moved, not a new block.

    Claude's second round of suggestions used to add a second call time and a
    second lunch at shifted times, and accepting them all left the day with two
    of each. Wording the title a little differently does not make it new either.
    """
    timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID, suggestions=[_suggestion(title="Travel to the pier")]
    )

    repeated_outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID, suggestions=[_suggestion(title="travel to the pier.")]
    )
    later_outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(
                title="Travel to the pier",
                starts_at_local=time(hour=18),
                ends_at_local=time(hour=18, minute=30),
            )
        ],
    )

    assert repeated_outcome.stored_entries == []
    assert "already on the schedule" in repeated_outcome.skipped_reasons[0]
    assert later_outcome.stored_entries == []
    assert "already on the schedule" in later_outcome.skipped_reasons[0]


def test_one_answer_cannot_suggest_the_same_activity_twice(
    timeline_service: TimelineService,
) -> None:
    """A block stored earlier in the same call counts as already on the schedule."""
    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(title="Call time"),
            _suggestion(
                title="Call time",
                starts_at_local=time(hour=18),
                ends_at_local=time(hour=18, minute=30),
            ),
        ],
    )

    assert len(outcome.stored_entries) == 1
    assert "already on the schedule" in outcome.skipped_reasons[0]


def test_an_activity_the_person_removed_is_not_suggested_again(
    timeline_service: TimelineService,
) -> None:
    """Dismissing a suggestion means Claude does not offer it on the next message."""
    first_outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID, suggestions=[_suggestion()]
    )
    timeline_service.set_timeline_entry_status(
        plan_id=PLAN_ID,
        timeline_entry_id=first_outcome.stored_entries[0].timeline_entry_id,
        timeline_status="removed",
    )

    second_outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID, suggestions=[_suggestion()]
    )

    assert second_outcome.stored_entries == []
    assert "removed by the person" in second_outcome.skipped_reasons[0]


def test_a_suggestion_overlapping_an_accepted_block_in_the_same_location_is_stored_with_a_warning(
    timeline_service: TimelineService,
) -> None:
    """Overlap may be intentional, so it is reported and not refused."""
    timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_activity_block(
            title="Set up the lights",
            start_minute_of_shoot_day=1020,
            end_minute_of_shoot_day=1080,
        ),
    )

    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(
                title="Travel",
                starts_at_local=time(hour=17, minute=30),
                ends_at_local=time(hour=18, minute=30),
            )
        ],
    )

    assert len(outcome.stored_entries) == 1
    assert len(outcome.overlap_warnings) == 1
    assert "Travel (17:30-18:30) overlaps Set up the lights (17:00-18:00) in the same location" in outcome.overlap_warnings[0]


def test_a_suggestion_overlapping_a_block_in_another_location_has_no_warning(
    timeline_service: TimelineService,
) -> None:
    """Work in two locations at the same time is normal, so it is not reported as an overlap."""
    timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_activity_block(
            title="Set up the lights",
            start_minute_of_shoot_day=1020,
            end_minute_of_shoot_day=1080,
        ),
    )

    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(
                entry_kind="shot_setup",
                title=None,
                shot_setup_name="Natural light",
                starts_at_local=time(hour=17, minute=30),
                ends_at_local=time(hour=18, minute=30),
            )
        ],
    )

    assert len(outcome.stored_entries) == 1
    assert outcome.overlap_warnings == []


def test_a_block_that_starts_where_an_accepted_block_ends_is_not_an_overlap(
    timeline_service: TimelineService,
) -> None:
    """Back-to-back blocks share only an edge, which is not shared time."""
    timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_activity_block(
            title="Set up the lights",
            start_minute_of_shoot_day=1020,
            end_minute_of_shoot_day=1080,
        ),
    )

    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(
                title="Travel",
                starts_at_local=time(hour=18),
                ends_at_local=time(hour=18, minute=30),
            )
        ],
    )

    assert outcome.overlap_warnings == []


def test_two_setups_in_the_same_location_overlapping_is_reported_with_a_warning(
    timeline_service: TimelineService, shot_list_service: FixedShotListService
) -> None:
    """Setups at one location cannot both be shot at once, so the overlap is reported by the location name."""
    shot_list_service.setups[1] = shot_list_service.setups[1].model_copy(
        update={"shot_location_id": ROOFTOP_LOCATION_ID}
    )
    timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_setup_block(
            shot_setup_id=NATURAL_LIGHT_SETUP_ID, start_minute_of_shoot_day=1020
        ),
    )

    outcome = timeline_service.suggest_timeline_entries(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(
                entry_kind="shot_setup",
                title=None,
                shot_setup_name="Backlit sunset",
                starts_at_local=time(hour=17, minute=5),
                ends_at_local=time(hour=17, minute=10),
            )
        ],
    )

    assert outcome.stored_descriptions == ["Backlit sunset (17:05-17:10, location Rooftop)"]
    assert any("overlaps setup Natural light" in warning for warning in outcome.overlap_warnings)
    assert all("in the same location" in warning for warning in outcome.overlap_warnings)


def _block_of_setup(*, shot_setup_id: UUID) -> TimelineEntry:
    """Return a setup block row for the given setup."""
    return build_timeline_entry_row(
        plan_id=PLAN_ID,
        title=None,
        entry_kind="shot_setup",
        shot_setup_id=shot_setup_id,
    )


def _block_of_shot(*, shot_id: UUID) -> TimelineEntry:
    """Return a shot block row for the given shot."""
    return build_timeline_entry_row(
        plan_id=PLAN_ID, title=None, entry_kind="shot", shot_id=shot_id
    )


def _find_location_name(
    *, entry: TimelineEntry, shot_list_service: FixedShotListService
) -> str:
    """Call `find_location_name_of_block` with the fixed shot list."""
    return find_location_name_of_block(
        entry=entry,
        shots=shot_list_service.shots,
        setups=shot_list_service.setups,
        locations=shot_list_service.locations,
    )


def test_a_setup_block_and_the_shot_blocks_of_that_setup_belong_to_the_setup_location(
    shot_list_service: FixedShotListService,
) -> None:
    """The row on the chart is the setup's location, for the setup block and for each of its shots."""
    setup_block = _block_of_setup(shot_setup_id=NATURAL_LIGHT_SETUP_ID)
    shot_block = _block_of_shot(shot_id=SKYLINE_SHOT_ID)

    assert _find_location_name(entry=setup_block, shot_list_service=shot_list_service) == "Rooftop"
    assert _find_location_name(entry=shot_block, shot_list_service=shot_list_service) == "Rooftop"


def test_a_block_follows_its_setup_when_the_setup_changes_location(
    shot_list_service: FixedShotListService,
) -> None:
    """Nothing about the location is stored on the block, so renaming or moving the setup moves the block."""
    shot_block = _block_of_shot(shot_id=SKYLINE_SHOT_ID)
    shot_list_service.locations[0] = shot_list_service.locations[0].model_copy(
        update={"location_name": "Pier"}
    )
    assert _find_location_name(entry=shot_block, shot_list_service=shot_list_service) == "Pier"

    shot_list_service.setups[0] = shot_list_service.setups[0].model_copy(
        update={"shot_location_id": None}
    )
    assert (
        _find_location_name(entry=shot_block, shot_list_service=shot_list_service)
        == NO_LOCATION_NAME
    )


def test_a_setup_with_no_location_a_shot_in_no_setup_and_a_vanished_shot_have_no_location(
    shot_list_service: FixedShotListService,
) -> None:
    """Everything creative that is not at a location is in the same "no location" row."""
    setup_without_location = _block_of_setup(shot_setup_id=BACKLIT_SETUP_ID)
    shot_of_that_setup = _block_of_shot(shot_id=SILHOUETTE_SHOT_ID)
    shot_in_no_setup = _block_of_shot(shot_id=LOOSE_SHOT_ID)
    shot_that_left_the_list = _block_of_shot(shot_id=uuid4())
    setup_that_left_the_list = _block_of_setup(shot_setup_id=uuid4())

    for entry in (
        setup_without_location,
        shot_of_that_setup,
        shot_in_no_setup,
        shot_that_left_the_list,
        setup_that_left_the_list,
    ):
        assert _find_location_name(entry=entry, shot_list_service=shot_list_service) == NO_LOCATION_NAME


def test_a_setup_pointing_at_a_location_that_is_not_listed_has_no_location(
    shot_list_service: FixedShotListService,
) -> None:
    """A dangling location id is shown in the "no location" row and never raises."""
    shot_list_service.locations = []

    setup_block = _block_of_setup(shot_setup_id=NATURAL_LIGHT_SETUP_ID)

    assert (
        _find_location_name(entry=setup_block, shot_list_service=shot_list_service)
        == NO_LOCATION_NAME
    )


@pytest.mark.parametrize(
    "entry_kind", ["arrive", "lighting_setup", "travel", "break", "packup", "other"]
)
def test_every_kind_of_activity_belongs_to_production(
    entry_kind: TimelineEntryKind, shot_list_service: FixedShotListService
) -> None:
    """An activity is not at one location, so it is in the "Production" row."""
    activity_block = build_timeline_entry_row(plan_id=PLAN_ID, entry_kind=entry_kind)

    assert (
        _find_location_name(entry=activity_block, shot_list_service=shot_list_service)
        == PRODUCTION_LOCATION_NAME
    )


def test_a_suggestion_for_an_activity_needs_a_title_and_a_shot_suggestion_needs_a_shot_title() -> None:
    """The tool answers Claude with an error when the name its kind needs is missing."""
    with pytest.raises(ValueError, match="needs a title"):
        _suggestion(entry_kind="travel", title=None)
    with pytest.raises(ValueError, match="needs shot_title"):
        _suggestion(entry_kind="shot", title=None, shot_title=None)
    with pytest.raises(ValueError, match="needs shot_setup_name"):
        _suggestion(entry_kind="shot_setup", title=None, shot_setup_name=None)


def test_a_suggested_clock_time_with_seconds_is_rejected_by_the_model() -> None:
    """The schedule counts whole minutes, so a time such as 17:07:30 is an error Claude can read."""
    with pytest.raises(ValueError, match="whole minute"):
        _suggestion(starts_at_local=time(hour=17, minute=7, second=30))


def test_a_suggested_clock_time_off_the_five_minute_marks_is_accepted() -> None:
    """Blocks may start on any minute, so 17:07 is a valid time."""
    suggestion = _suggestion(starts_at_local=time(hour=17, minute=7))

    assert suggestion.starts_at_local == time(hour=17, minute=7)


def test_the_context_text_lists_blocks_with_their_location_setups_and_shots_without_ids(
    timeline_service: TimelineService,
) -> None:
    """Claude reads names, locations, local times, locks, and statuses, never ids."""
    activity_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_activity_block()
    )
    timeline_service.update_timeline_entry(
        plan_id=PLAN_ID,
        timeline_entry_id=activity_entry.timeline_entry_id,
        entry_update=TimelineEntryUpdate(is_locked=True),
    )
    shot_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )

    context_text = timeline_service.describe_timeline_context(plan_id=PLAN_ID)

    assert "a setup block is exactly its shots" in context_text
    assert "- Natural light" in context_text
    assert "- 16:00-16:30 Arrive and scout (arrive, location Production, locked, accepted)" in context_text
    assert "- 17:00-17:05 Skyline from the pier (shot, location Rooftop, accepted)" in context_text
    assert "- Backlit sunset" in context_text
    assert "- Skyline from the pier (accepted, setup Natural light)" in context_text
    assert "- Loose idea (accepted, no setup)" in context_text
    assert "about" not in context_text.split("Shots on this plan:")[1]
    for stored_id in (
        activity_entry.timeline_entry_id,
        shot_entry.timeline_entry_id,
        SKYLINE_SHOT_ID,
        NATURAL_LIGHT_SETUP_ID,
    ):
        assert str(stored_id) not in context_text


def test_the_context_text_leaves_out_a_block_whose_shot_left_the_list(
    timeline_service: TimelineService,
    shot_list_service: FixedShotListService,
) -> None:
    """A block of a removed shot has no name to give Claude, so its line is not written."""
    shot_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )
    shot_list_service.shots = [
        shot for shot in shot_list_service.shots if shot.shot_id != SKYLINE_SHOT_ID
    ]

    context_text = timeline_service.describe_timeline_context(plan_id=PLAN_ID)

    assert "no longer on the list" not in context_text
    assert str(shot_entry.timeline_entry_id) not in context_text
    assert "17:00-17:05" not in context_text


def test_the_shot_schedule_text_says_when_nothing_is_scheduled(
    timeline_service: TimelineService,
) -> None:
    """Claude is told the person has not placed any shot, so it does not assume a time."""
    schedule_text = timeline_service.describe_shot_schedule(plan_id=PLAN_ID)

    assert "Nothing is on the Shoot Day schedule yet" in schedule_text


def test_the_shot_schedule_text_lists_scheduled_shots_and_setups_but_not_activities_or_removed_blocks(
    timeline_service: TimelineService,
) -> None:
    """Only shot and setup blocks say where a creative item is, and an unscheduled block says nothing."""
    timeline_service.add_timeline_entry(plan_id=PLAN_ID, new_entry=_activity_block())
    scheduled_shot_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID, new_entry=_shot_block(shot_id=SKYLINE_SHOT_ID)
    )
    timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_setup_block(
            shot_setup_id=BACKLIT_SETUP_ID,
            start_minute_of_shoot_day=1100,
            end_minute_of_shoot_day=1160,
        ),
    )
    unscheduled_shot_entry = timeline_service.add_timeline_entry(
        plan_id=PLAN_ID,
        new_entry=_shot_block(shot_id=PIER_SHOT_ID, start_minute_of_shoot_day=1200),
    )
    timeline_service.set_timeline_entry_status(
        plan_id=PLAN_ID,
        timeline_entry_id=unscheduled_shot_entry.timeline_entry_id,
        timeline_status="removed",
    )

    schedule_text = timeline_service.describe_shot_schedule(plan_id=PLAN_ID)

    assert "- Skyline from the pier: 17:00-17:05" in schedule_text
    assert "- setup Backlit sunset: 18:20-18:25" in schedule_text
    assert "- Silhouette: 18:20-18:25" in schedule_text
    assert "Arrive and scout" not in schedule_text
    assert "Pier detail" not in schedule_text
    assert str(scheduled_shot_entry.timeline_entry_id) not in schedule_text
    assert str(SKYLINE_SHOT_ID) not in schedule_text
