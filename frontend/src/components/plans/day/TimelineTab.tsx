import { useEffect, useMemo, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react"
import { useSearchParams } from "react-router-dom"
import type { TimelineEntry, TimelineEntryUpdate, TimelineTimeChange } from "../../../api/timelineTypes.ts"
import { useShowSnackbar } from "../../../contexts/snackbarContext.ts"
import { useScheduleDrag, type DragPreview, type PaletteDragItem } from "../../../hooks/useScheduleDrag.ts"
import { useShootDay } from "../../../hooks/useShootDay.ts"
import { useShots } from "../../../hooks/useShots.ts"
import { useTimeline } from "../../../hooks/useTimeline.ts"
import { useTimelineChange } from "../../../hooks/useTimelineChange.ts"
import { useToggledIds } from "../../../hooks/useToggledIds.ts"
import { buildEntryNamer, buildShotSetupIdByShotId } from "../../../schedule/entryNames.ts"
import {
  MINUTES_PER_HOUR,
  DEFAULT_SCHEDULE_ZOOM,
  SCHEDULE_ZOOMS,
  minuteToRems,
  roundMinuteUpToStep,
  type MinuteRange,
  type ScheduleZoom,
} from "../../../schedule/scheduleMinutes.ts"
import { planLinkedResize } from "../../../schedule/linkedResize.ts"
import { buildRowKeyOfBlock, buildScheduleRows } from "../../../schedule/scheduleRows.ts"
import { isArrangementDifferent, moveLocationToPosition } from "../../../shots/shotListLayout.ts"
import { conflictedEntryIdsOf, findTimelineConflicts } from "../../../schedule/timelineConflicts.ts"
import {
  completeSetupChanges,
  isSetupBlockWithShots,
  limitSetupResizeToShots,
  isShotBlockOfScheduledSetup,
} from "../../../schedule/setupBlockFit.ts"
import { findFoldableSetupEntryIds } from "../../../schedule/timelineLayout.ts"
import { keyboardEditOf } from "../../../schedule/timelineKeyboard.ts"
import { applyTimeChanges, planTimelineChange } from "../../../schedule/timelineRipple.ts"
import { Button } from "../../Button.tsx"
import { ErrorMessage } from "../../ErrorMessage.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { SegmentedToggle, type SegmentedToggleChoice } from "../../SegmentedToggle.tsx"
import { conditionsRefreshKeyOf } from "../../sun/conditionsRefreshKey.ts"
import { SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { AddItemButton } from "../PlanItemParts.tsx"
import { PlanSectionHeader } from "../PlanSectionHeader.tsx"
import { usePlanSectionContext } from "../planSectionContext.ts"
import { RippleDecisionDialog } from "./RippleDecisionDialog.tsx"
import { RippleShotsToggle } from "./RippleShotsToggle.tsx"
import { ScheduleConflictList } from "./ScheduleConflictList.tsx"
import { ShootDayGantt } from "./ShootDayGantt.tsx"
import { TimelineEntryForm, type TimelineFormValues } from "./TimelineEntryForm.tsx"
import { TimelineEntryPopover } from "./TimelineEntryPopover.tsx"
import { TimelineEntryRow } from "./TimelineEntryRow.tsx"
import { UnscheduledPalette } from "./UnscheduledPalette.tsx"
import {
  BLOCK_SIZES,
  DEFAULT_BLOCK_SIZE,
  DEFAULT_LOCATION_LABEL_WIDTH_REMS,
  type BlockSize,
} from "./scheduleChartSizes.ts"
import { scheduleRangeOf, shootWindowMinutesOfPlan } from "./shootDayLightMath.ts"
import { ClaudeSuggestionsSection } from "../ClaudeSuggestionsSection.tsx"
import { clockChangeOnShootDate } from "../../../schedule/clockChange.ts"

const ASK_CLAUDE_FOR_TIMELINE_MESSAGE =
  "Plan my shoot day. Build the schedule from the confirmed window, the sun times that day, and my setups and shots: schedule each setup as one block (its shots follow it, and I will set their lengths myself), add a block for a shot only when it is in no setup, and add arrive, lighting setup, travel, break, and pack up blocks."

// Where a block added with the Add button starts when the plan has no shoot window.
const FALLBACK_START_MINUTE = 9 * MINUTES_PER_HOUR

// Where a block added without a drag starts: the first 5-minute mark inside the
// shoot window, or the fallback when the plan has no window. The window's own
// start can be 06:17, and the server refuses a block that is not on a 5-minute
// mark, so the start is moved forward to 06:20.
function newBlockStartMinuteOf(shootWindow: MinuteRange | null): number {
  return shootWindow === null ? FALLBACK_START_MINUTE : roundMinuteUpToStep(shootWindow.startMinutes)
}

// How far right of the location names the start of the shoot window lands when the chart jumps to it.
const SHOOT_WINDOW_START_MARGIN_REMS = 2

// The block a palette item becomes when it is scheduled. A drop sends it as the
// new block, and the chart reads its row from it while the item is still being
// dragged, so the drop preview is drawn in the row where the block will land.
function blockOfPaletteItem(item: PaletteDragItem) {
  return {
    entry_kind: item.paletteKind === "shot" ? ("shot" as const) : ("shot_setup" as const),
    shot_id: item.shotId,
    shot_setup_id: item.shotSetupId,
  }
}

const zoomChoices: SegmentedToggleChoice<ScheduleZoom["zoomKey"]>[] = [
  { value: "hour", label: SCHEDULE_ZOOMS[0].label, iconName: "zoom_out" },
  { value: "half_hour", label: SCHEDULE_ZOOMS[1].label, iconName: "zoom_in" },
  { value: "quarter_hour", label: SCHEDULE_ZOOMS[2].label, iconName: "zoom_in_map" },
  { value: "five_minutes", label: SCHEDULE_ZOOMS[3].label, iconName: "pinch" },
]

const blockSizeChoices: SegmentedToggleChoice<BlockSize["blockSizeKey"]>[] = BLOCK_SIZES.map((blockSize) => ({
  value: blockSize.blockSizeKey,
  label: blockSize.label,
}))

// The Timeline tab (the plan's `day` section): the production schedule of the
// shoot, drawn as a Gantt chart. Each row is a location of the shot list, and
// each block is a bar from its start to its end. A block is in the row of its
// setup's location, so changing a setup's location on the Shots tab moves its
// blocks here; "No location" and "Production" (for activities) rows appear when
// a block is in them (`scheduleRows.ts`). The shot list holds what to shoot, and
// this tab holds when and for how long: a block is a whole setup, a single shot,
// or an activity such as arriving or travelling. A setup is scheduled together
// with its shots, each 5 minutes long one after another, and the setup's block
// is always as long as its shots, so the person stretches the shots and the
// setup follows, or resizes the setup and its shots share the change equally
// (`setupBlockFit.ts`, `setupResize.ts`). The day's light is drawn above the
// rows. A person drags a setup or a shot from the palette onto the chart, drags a
// block sideways to move it in time (a setup takes its shots along), drags the
// ends of a block to resize it, or clicks a block to open a popover beside it
// and type exact times. When a move or a resize would shift later shots, the
// plan's "Ripple shots" setting decides whether they shift at once or the person
// is asked first. Claude's suggested blocks are dashed on the chart and wait in a
// list to be accepted or dismissed. Every time is the shoot city's clock.
export function TimelineTab() {
  const { plan } = usePlanSectionContext()
  const showSnackbar = useShowSnackbar()
  const {
    timeline,
    loadErrorMessage,
    actionErrorMessage,
    createEntry,
    editEntry,
    changeEntryStatus,
    moveEntries,
  } = useTimeline(plan.plan_id)
  const {
    shotList,
    loadErrorMessage: shotListLoadErrorMessage,
    actionErrorMessage: shotListActionErrorMessage,
    arrangeShotList,
  } = useShots(plan.plan_id)
  const { shootDay, unavailableMessage, isLoading } = useShootDay(plan.plan_id, conditionsRefreshKeyOf(plan))
  const [searchParams, setSearchParams] = useSearchParams()
  const [locationLabelWidthRems, setLocationLabelWidthRems] = useState(DEFAULT_LOCATION_LABEL_WIDTH_REMS)
  const [zoom, setZoom] = useState<ScheduleZoom>(DEFAULT_SCHEDULE_ZOOM)
  const [blockSize, setBlockSize] = useState<BlockSize>(DEFAULT_BLOCK_SIZE)
  const [isAddFormOpen, setIsAddFormOpen] = useState(false)
  const {
    toggledIds: collapsedSetupEntryIds,
    toggleItem: toggleSetupCollapsed,
    replaceToggledItems: replaceCollapsedSetups,
  } = useToggledIds()
  const scrollContainerRef = useRef<HTMLDivElement>(null)

  const shots = shotList === null ? [] : shotList.shots
  const setups = shotList === null ? [] : shotList.setups
  const locations = shotList === null ? [] : shotList.locations
  const entries = timeline === null ? [] : timeline.entries
  // The rows come from the shot list, so the chart waits for it as well as for
  // the schedule. Until the shot list arrives, every setup and shot would be
  // placed in "No location" and then jump to its real location.
  const isChartReady = timeline !== null && shotList !== null
  const nameOfEntry = buildEntryNamer(shots, setups)
  const shotSetupIdByShotId = buildShotSetupIdByShotId(shots)
  const rowKeyOfBlock = buildRowKeyOfBlock({ locations, setups, shots })
  const shootWindow = shootWindowMinutesOfPlan(plan)
  const range = scheduleRangeOf({ shootDay, shootWindow, entries })
  const selectedEntryId = searchParams.get("entry")
  const selectedEntry = entries.find((entry) => entry.timeline_entry_id === selectedEntryId) ?? null
  const foldableSetupEntryIds = findFoldableSetupEntryIds(entries, shotSetupIdByShotId)
  const areAllSetupsCollapsed =
    foldableSetupEntryIds.length > 0 &&
    foldableSetupEntryIds.every((setupEntryId) => collapsedSetupEntryIds.has(setupEntryId))
  const suggestedEntries = entries.filter((entry) => entry.timeline_status === "suggested")

  const { requestBlockChange, requestLinkedResize, pendingDecision, answerPendingDecision } = useTimelineChange({
    entries,
    rippleShots: plan.ripple_shots,
    moveEntries,
    nameOfEntry,
    shotSetupIdByShotId,
    rowKeyOfEntry: rowKeyOfBlock,
  })

  function selectEntry(timelineEntryId: string | null) {
    setIsAddFormOpen(false)
    if (timelineEntryId === null) {
      setSearchParams({}, { replace: true })
    } else {
      setSearchParams({ entry: timelineEntryId }, { replace: true })
    }
  }

  function buildNewEntryFromPaletteItem(item: PaletteDragItem, dragPreview: DragPreview) {
    return {
      ...blockOfPaletteItem(item),
      start_minute_of_shoot_day: dragPreview.startMinute,
      end_minute_of_shoot_day: dragPreview.endMinute,
    }
  }

  function handleDropBlock(entry: TimelineEntry, dragPreview: DragPreview) {
    const hasChanged =
      dragPreview.startMinute !== entry.start_minute_of_shoot_day ||
      dragPreview.endMinute !== entry.end_minute_of_shoot_day
    if (!hasChanged) {
      return
    }
    const editedBlock = {
      timelineEntryId: entry.timeline_entry_id,
      startMinute: dragPreview.startMinute,
      endMinute: dragPreview.endMinute,
    }
    if (dragPreview.linkedEdge === null) {
      requestBlockChange(editedBlock)
    } else {
      requestLinkedResize(editedBlock, dragPreview.linkedEdge)
    }
  }

  const drag = useScheduleDrag({
    rangeStartMinute: range.startMinutes,
    remsPerHour: zoom.remsPerHour,
    scrollContainerRef,
    onDropBlock: handleDropBlock,
    onDropPaletteItem: (item, dragPreview) => {
      void createEntry(buildNewEntryFromPaletteItem(item, dragPreview))
    },
  })

  // The accessible way to schedule a shot or a setup: no pointer needed. The
  // block starts at the first 5-minute mark of the shoot window, in the row of
  // its location, and the person moves it with the keyboard or the form.
  function addPaletteItemToSchedule(item: PaletteDragItem) {
    const startMinute = newBlockStartMinuteOf(shootWindow)
    void createEntry(
      buildNewEntryFromPaletteItem(item, {
        startMinute,
        endMinute: startMinute + item.durationMinutes,
        linkedEdge: null,
      }),
    )
  }

  function handleEntryKeyDown(keyEvent: ReactKeyboardEvent, entry: TimelineEntry) {
    if (keyEvent.key === "Escape") {
      selectEntry(null)
      return
    }
    const keyboardEdit = keyboardEditOf({
      key: keyEvent.key,
      shiftKey: keyEvent.shiftKey,
      entry,
      isEndSetByShots: isSetupBlockWithShots(entry, entries, shotSetupIdByShotId),
    })
    if (keyboardEdit !== null) {
      keyEvent.preventDefault()
      requestBlockChange(keyboardEdit)
    }
  }

  async function saveEditedEntry(entry: TimelineEntry, formValues: TimelineFormValues): Promise<boolean> {
    const fieldUpdate: TimelineEntryUpdate = {}
    const isActivity = entry.entry_kind !== "shot" && entry.entry_kind !== "shot_setup"
    if (isActivity && formValues.title !== entry.title) {
      fieldUpdate.title = formValues.title
    }
    if (isActivity && formValues.entryKind !== entry.entry_kind) {
      fieldUpdate.entry_kind = formValues.entryKind
    }
    if (formValues.isLocked !== entry.is_locked) {
      fieldUpdate.is_locked = formValues.isLocked
    }
    if (Object.keys(fieldUpdate).length > 0) {
      const wereFieldsSaved = await editEntry(entry.timeline_entry_id, fieldUpdate)
      if (!wereFieldsSaved) {
        return false
      }
    }
    const haveTimesChanged =
      formValues.startMinute !== entry.start_minute_of_shoot_day ||
      formValues.endMinute !== entry.end_minute_of_shoot_day
    if (haveTimesChanged) {
      requestBlockChange({
        timelineEntryId: entry.timeline_entry_id,
        startMinute: formValues.startMinute,
        endMinute: formValues.endMinute,
      })
    }
    return true
  }

  function addActivity(formValues: TimelineFormValues): Promise<boolean> {
    return createEntry({
      entry_kind: formValues.entryKind,
      title: formValues.title,
      start_minute_of_shoot_day: formValues.startMinute,
      end_minute_of_shoot_day: formValues.endMinute,
      is_locked: formValues.isLocked,
    })
  }

  // Unscheduling removes only the block. The shot or setup it stood for stays on
  // the shot list, and Undo brings the block back.
  async function unscheduleEntry(entry: TimelineEntry) {
    const wasChanged = await changeEntryStatus(entry.timeline_entry_id, "removed")
    if (!wasChanged) {
      return
    }
    selectEntry(null)
    showSnackbar({
      tone: "success",
      message: `${nameOfEntry(entry)} is off the schedule.`,
      action: { label: "Undo", onClick: () => void changeEntryStatus(entry.timeline_entry_id, "accepted") },
    })
  }

  // What the chart draws while a drag or a decision is in progress: the dragged
  // block at its dragged position, and where the later shots would land.
  const draggedBlockAtPointer =
    drag.dragPreview !== null && drag.draggedEntryId !== null
      ? {
          timelineEntryId: drag.draggedEntryId,
          startMinute: drag.dragPreview.startMinute,
          endMinute: drag.dragPreview.endMinute,
        }
      : null
  // A setup block cannot be dragged shorter than its shots allow, so the chart
  // stops it where a drop would.
  const activeDragChange =
    draggedBlockAtPointer === null
      ? null
      : limitSetupResizeToShots(entries, draggedBlockAtPointer, shotSetupIdByShotId)
  // With Command held, the neighbor across the dragged edge follows it and nothing
  // ripples, so a linked drag has no ripple plan. (A setup block has no neighbor to
  // follow: its opposite edge moves instead, and the drag is planned like any resize.)
  const linkedEdge = drag.dragPreview === null ? null : drag.dragPreview.linkedEdge
  const dragLinkedResizePlan =
    activeDragChange === null || linkedEdge === null
      ? null
      : planLinkedResize({ entries, editedBlock: activeDragChange, linkedEdge, rowKeyOfEntry: rowKeyOfBlock })
  // While a linked resize is previewed, `<body data-schedule-linked>` makes
  // `index.css` show the two-arrow cursor. It follows the plan and not the Command
  // key, because Command with no touching shot to move is an ordinary resize and
  // its cursor must stay the bracket.
  const isLinkedResizePreviewed = dragLinkedResizePlan !== null
  useEffect(() => {
    if (!isLinkedResizePreviewed) {
      return
    }
    document.body.dataset.scheduleLinked = ""
    return () => {
      delete document.body.dataset.scheduleLinked
    }
  }, [isLinkedResizePreviewed])
  const dragChangePlan =
    activeDragChange === null || dragLinkedResizePlan !== null
      ? null
      : planTimelineChange({ entries, editedBlock: activeDragChange, nameOfEntry, rowKeyOfEntry: rowKeyOfBlock })
  let editedChangesShownOnChart: TimelineTimeChange[] = []
  if (pendingDecision !== null) {
    editedChangesShownOnChart = [pendingDecision.changePlan.editedChange]
  } else if (dragLinkedResizePlan !== null) {
    editedChangesShownOnChart = [dragLinkedResizePlan.editedChange, dragLinkedResizePlan.neighborChange]
  } else if (dragChangePlan !== null) {
    editedChangesShownOnChart = [dragChangePlan.editedChange]
  }
  // A dragged setup shows its shots moving with it, and a dragged shot shows its
  // setup growing or shrinking, exactly as they will be saved.
  const changesShownOnChart = completeSetupChanges(entries, editedChangesShownOnChart, shotSetupIdByShotId)
  const displayedEntries = applyTimeChanges(entries, changesShownOnChart)
  const ripplePreviewChanges =
    pendingDecision !== null
      ? pendingDecision.changePlan.laterShotChanges
      : plan.ripple_shots && dragChangePlan !== null
        ? dragChangePlan.laterShotChanges
        : []
  const isRipplePreviewBlocked =
    pendingDecision !== null
      ? pendingDecision.changePlan.blockedReasons.length > 0
      : dragChangePlan !== null && dragChangePlan.blockedReasons.length > 0

  // Worked out once per shoot day, not on every render: a drag renders many times a second.
  const shootDayTimezoneName = shootDay?.timezone_name ?? null
  const shootDayDate = shootDay?.shoot_date ?? null
  const clockChange = useMemo(
    () =>
      shootDayTimezoneName === null || shootDayDate === null
        ? null
        : clockChangeOnShootDate(shootDayTimezoneName, shootDayDate),
    [shootDayTimezoneName, shootDayDate],
  )
  const conflicts = findTimelineConflicts({
    entries: displayedEntries,
    shootWindow,
    shotSetupIdByShotId,
    rowKeyOfEntry: rowKeyOfBlock,
    clockChange,
  })
  const conflictedEntryIds = conflictedEntryIdsOf(conflicts)

  // Scrolls the chart so the start of the confirmed shoot window sits a small
  // margin to the right of the location names. The chart opens at the start of the
  // day, where the shoot usually is not. Aligning the start, not the middle,
  // keeps the first minutes of the window in view at every zoom, because a
  // window wider than the screen would otherwise be cut off on both sides.
  function scrollShootWindowIntoView() {
    const scrollContainer = scrollContainerRef.current
    if (scrollContainer === null || shootWindow === null) {
      return
    }
    const remInPixels = Number.parseFloat(getComputedStyle(document.documentElement).fontSize)
    const windowStartOffsetPixels =
      minuteToRems(shootWindow.startMinutes, range.startMinutes, zoom.remsPerHour) * remInPixels
    const startMarginPixels = SHOOT_WINDOW_START_MARGIN_REMS * remInPixels
    scrollContainer.scrollLeft = Math.max(0, windowStartOffsetPixels - startMarginPixels)
  }

  const shootWindowStartMinutes = shootWindow === null ? null : shootWindow.startMinutes
  const rangeStartMinutes = range.startMinutes
  // Runs when the chart first appears and when the window or the zoom changes. It
  // does not run on a drag or an edit, so it never fights the person's scrolling.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(scrollShootWindowIntoView, [isChartReady, shootWindowStartMinutes, rangeStartMinutes, zoom.zoomKey])

  // Opens a block named by `?entry=`, such as the link on a shot card: unfolds
  // the setup that holds a hidden shot block, and scrolls the block into view.
  // "nearest" scrolls only when the block is out of view, and only as far as
  // needed, so a click on a block the person can already see leaves the chart
  // where it is.
  useEffect(() => {
    if (selectedEntry === null) {
      return
    }
    const holdingSetupEntry =
      selectedEntry.shot_id === null
        ? undefined
        : entries.find(
            (entry) =>
              entry.entry_kind === "shot_setup" &&
              entry.shot_setup_id === shotSetupIdByShotId.get(selectedEntry.shot_id ?? ""),
          )
    if (holdingSetupEntry !== undefined && collapsedSetupEntryIds.has(holdingSetupEntry.timeline_entry_id)) {
      toggleSetupCollapsed(holdingSetupEntry.timeline_entry_id)
    }
    document
      .querySelector(`[data-entry-id="${selectedEntry.timeline_entry_id}"]`)
      ?.scrollIntoView({ block: "nearest", inline: "nearest" })
    // Only a change of the selected block should open or scroll anything.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedEntryId, isChartReady])

  // A row is a location of the shot list, so moving a row saves the new order of
  // the locations, the same order the Shots tab shows. The location's setups and
  // shots go along, so its blocks are drawn in the row at its new place.
  function moveLocationRow(shotLocationId: string, targetIndex: number) {
    if (shotList === null) {
      return
    }
    const rearrangedShotList = moveLocationToPosition(shotList, shotLocationId, targetIndex)
    if (isArrangementDifferent(shotList, rearrangedShotList)) {
      void arrangeShotList(rearrangedShotList)
    }
  }

  const scheduleRows = buildScheduleRows({
    locations,
    entries,
    rowKeyOfBlock,
    draggedBlock: drag.draggedPaletteItem === null ? null : blockOfPaletteItem(drag.draggedPaletteItem),
  })
  const rowNameByRowKey = new Map(scheduleRows.map((row) => [row.rowKey, row.rowName]))

  return (
    <div className="flex flex-col gap-6">
      <PlanSectionHeader
        description="The production schedule of your shoot. Drag a setup onto the chart and its shots come with it, 5 minutes each. Each row is a location from your shot list, and a setup lands in its own location's row. Drag a row by its grip to reorder the locations, and its blocks move with it. Stretch a shot and its setup grows to fit, or resize the setup and its shots share the change. Add arrival, travel, and breaks. The shot list holds what to shoot; this holds when and for how long."
        askClaude={{
          buttonLabel: "Plan the day",
          sessionName: "Timeline",
          message: ASK_CLAUDE_FOR_TIMELINE_MESSAGE,
          summary:
            "Claude builds the schedule from your shoot window, the sun times, and your setups: each setup becomes one block, plus arrival, travel, break, and pack up blocks.",
        }}
        actions={
          <AddItemButton
            label="Add activity"
            onPress={() => {
              selectEntry(null)
              setIsAddFormOpen(true)
            }}
          />
        }
      />
      {isAddFormOpen ? (
        <TimelineEntryForm
          editedEntry={null}
          editedBlockName=""
          shootWindow={shootWindow}
          newBlockStartMinute={newBlockStartMinuteOf(shootWindow)}
          isEndSetByShots={false}
          isShotOfScheduledSetup={false}
          isInPopover={false}
          onSave={addActivity}
          onUnschedule={() => setIsAddFormOpen(false)}
          onCancel={() => setIsAddFormOpen(false)}
        />
      ) : null}
      {loadErrorMessage === null ? null : <ErrorMessage message={loadErrorMessage} />}
      {shotListLoadErrorMessage === null ? null : <ErrorMessage message={shotListLoadErrorMessage} />}
      {actionErrorMessage === null ? null : <ErrorMessage message={actionErrorMessage} />}
      {shotListActionErrorMessage === null ? null : <ErrorMessage message={shotListActionErrorMessage} />}
      {isLoading ? <p className="text-body-md text-outline">Loading the shoot day…</p> : null}
      {unavailableMessage === null ? null : (
        <p className="rounded-shape-md border border-dashed border-surface-container-high px-6 py-4 text-center text-body-lg text-on-surface-variant">
          {unavailableMessage} The light tracks need an approved location and a date and time window. You can still
          build the schedule below.
        </p>
      )}
      {isChartReady ? (
        <section className="flex flex-col gap-3" aria-label="The shoot day schedule">
          <div className="flex flex-wrap items-center gap-3">
            <SegmentedToggle
              ariaLabel="Chart zoom"
              choices={zoomChoices}
              selectedValue={zoom.zoomKey}
              onSelect={(zoomKey) =>
                setZoom(SCHEDULE_ZOOMS.find((candidate) => candidate.zoomKey === zoomKey) ?? SCHEDULE_ZOOMS[0])
              }
            />
            <SegmentedToggle
              ariaLabel="Block and picture size"
              choices={blockSizeChoices}
              selectedValue={blockSize.blockSizeKey}
              onSelect={(blockSizeKey) =>
                setBlockSize(BLOCK_SIZES.find((candidate) => candidate.blockSizeKey === blockSizeKey) ?? DEFAULT_BLOCK_SIZE)
              }
            />
            {shootWindow === null ? null : (
              <Button type="button" className={SECONDARY_BUTTON_CLASS_NAME} onClick={scrollShootWindowIntoView}>
                <MaterialIcon size="md" name="my_location" />
                Jump to shoot window
              </Button>
            )}
            <Button
              type="button"
              className={SECONDARY_BUTTON_CLASS_NAME}
              disabled={foldableSetupEntryIds.length === 0}
              onClick={() => replaceCollapsedSetups(areAllSetupsCollapsed ? [] : foldableSetupEntryIds)}
            >
              <MaterialIcon size="md" name={areAllSetupsCollapsed ? "unfold_more" : "unfold_less"} />
              {areAllSetupsCollapsed ? "Expand all setups" : "Collapse all setups"}
            </Button>
            <div className="ml-auto flex items-center gap-3">
              <RippleShotsToggle plan={plan} />
            </div>
          </div>
          <ShootDayGantt
            shootDay={shootDay}
            shootWindow={shootWindow}
            range={range}
            zoom={zoom}
            blockSize={blockSize}
            locationLabelWidthRems={locationLabelWidthRems}
            onLocationLabelWidthChange={setLocationLabelWidthRems}
            rows={scheduleRows}
            onLocationRowMoved={moveLocationRow}
            rowKeyOfEntry={rowKeyOfBlock}
            entries={displayedEntries}
            savedEntries={entries}
            ripplePreviewChanges={ripplePreviewChanges}
            isRipplePreviewBlocked={isRipplePreviewBlocked}
            shots={shots}
            setups={setups}
            selectedEntryId={selectedEntryId}
            collapsedSetupEntryIds={collapsedSetupEntryIds}
            conflictedEntryIds={conflictedEntryIds}
            shotSetupIdByShotId={shotSetupIdByShotId}
            nameOfEntry={nameOfEntry}
            palettePreview={
              drag.draggedPaletteItem !== null && drag.dragPreview !== null
                ? {
                    dragPreview: drag.dragPreview,
                    label: drag.draggedPaletteItem.label,
                    rowKey: rowKeyOfBlock(blockOfPaletteItem(drag.draggedPaletteItem)),
                  }
                : null
            }
            scrollContainerRef={scrollContainerRef}
            drag={drag}
            onSelectEntry={selectEntry}
            onToggleSetupExpanded={toggleSetupCollapsed}
            onEntryKeyDown={handleEntryKeyDown}
          />
        </section>
      ) : (
        <p className="text-body-md text-outline">Loading the schedule…</p>
      )}
      <ScheduleConflictList
        conflicts={conflicts}
        entries={displayedEntries}
        rows={scheduleRows}
        rowKeyOfEntry={rowKeyOfBlock}
        shootWindow={shootWindow}
        clockChange={clockChange}
        nameOfEntry={nameOfEntry}
        onSelectEntry={selectEntry}
      />
      {selectedEntry === null ? null : (
        <TimelineEntryPopover
          anchorEntryId={selectedEntry.timeline_entry_id}
          ariaLabel={`Edit ${nameOfEntry(selectedEntry)}`}
          onClose={() => selectEntry(null)}
        >
          <TimelineEntryForm
            key={selectedEntry.timeline_entry_id}
            editedEntry={selectedEntry}
            editedBlockName={nameOfEntry(selectedEntry)}
            shootWindow={shootWindow}
            newBlockStartMinute={selectedEntry.start_minute_of_shoot_day}
            isEndSetByShots={isSetupBlockWithShots(selectedEntry, entries, shotSetupIdByShotId)}
            isShotOfScheduledSetup={isShotBlockOfScheduledSetup(selectedEntry, entries, shotSetupIdByShotId)}
            isInPopover
            onSave={(formValues) => saveEditedEntry(selectedEntry, formValues)}
            onUnschedule={() => void unscheduleEntry(selectedEntry)}
            onCancel={() => selectEntry(null)}
          />
        </TimelineEntryPopover>
      )}
      {suggestedEntries.length > 0 ? (
        <ClaudeSuggestionsSection suggestionCount={suggestedEntries.length}>
          <div className="flex flex-col gap-3">
            {suggestedEntries.map((entry) => (
              <TimelineEntryRow
                key={entry.timeline_entry_id}
                timelineEntry={entry}
                displayName={nameOfEntry(entry)}
                rowName={rowNameByRowKey.get(rowKeyOfBlock(entry)) ?? ""}
                onShowOnChart={() => selectEntry(entry.timeline_entry_id)}
                onAccept={() => void changeEntryStatus(entry.timeline_entry_id, "accepted")}
                onDismiss={() => void changeEntryStatus(entry.timeline_entry_id, "removed")}
              />
            ))}
          </div>
        </ClaudeSuggestionsSection>
      ) : null}
      {shotList === null ? null : (
        <UnscheduledPalette
          shotList={shotList}
          entries={entries}
          onStartPaletteDrag={drag.startPaletteDrag}
          onAddToSchedule={addPaletteItemToSchedule}
        />
      )}
      {pendingDecision === null ? null : (
        <RippleDecisionDialog pendingDecision={pendingDecision} onAnswer={answerPendingDecision} />
      )}
    </div>
  )
}
