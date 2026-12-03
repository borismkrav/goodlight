import type { PointerEvent as ReactPointerEvent } from "react"
import type { Shot, ShotList, ShotSetup } from "../../../api/shotTypes.ts"
import type { TimelineEntry } from "../../../api/timelineTypes.ts"
import type { PaletteDragItem } from "../../../hooks/useScheduleDrag.ts"
import { SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { defaultDurationOfSetupBlock } from "../../../schedule/newBlockDefaults.ts"
import { DEFAULT_SHOT_BLOCK_MINUTES } from "../../../schedule/scheduleMinutes.ts"
import { formatDurationMinutes } from "../../../schedule/scheduleMinutes.ts"
import { findBlockOfSetup } from "../../../schedule/shotScheduleSummary.ts"
import { formatShotNumber, buildShotListLayout, letterForSetupPosition } from "../../../shots/shotListLayout.ts"
import { Button } from "../../Button.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { entryKindBlockClassNames, entryKindIconNames } from "./dayLabels.ts"

type UnscheduledPaletteProps = {
  shotList: ShotList
  entries: TimelineEntry[]
  onStartPaletteDrag: (pointerEvent: ReactPointerEvent, item: PaletteDragItem) => void
  // The accessible way to schedule: put the item on the chart without dragging.
  onAddToSchedule: (item: PaletteDragItem) => void
}

type PaletteRowProps = {
  item: PaletteDragItem
  iconName: string
  iconClassName: string
  title: string
  note: string | null
  onStartPaletteDrag: (pointerEvent: ReactPointerEvent, item: PaletteDragItem) => void
  onAddToSchedule: (item: PaletteDragItem) => void
}

// The icon of a setup in this list. A setup holds its shots like a folder holds
// files, so the list draws it as one.
const SETUP_FOLDER_ICON_NAME = "folder"

// One shot or setup that has no block yet. The left part is dragged onto the
// chart, where the block lands in the row of its location. The Add button does
// the same without a pointer, putting the block at the start of the shoot
// window.
function PaletteRow({ item, iconName, iconClassName, title, note, onStartPaletteDrag, onAddToSchedule }: PaletteRowProps) {
  return (
    <li className="flex items-center gap-2 rounded-shape-sm border border-surface-container-high/60 bg-surface-container px-2">
      <div
        role="presentation"
        className="flex min-w-0 flex-1 cursor-grab touch-none select-none items-center gap-2 py-2"
        onPointerDown={(pointerEvent) => onStartPaletteDrag(pointerEvent, item)}
      >
        <span className={`flex size-6 shrink-0 items-center justify-center rounded-shape-xs border ${iconClassName}`}>
          <MaterialIcon size="sm" name={iconName} />
        </span>
        <span className="flex min-w-0 flex-1 flex-col">
          <TruncatedText text={title} className="min-w-0 text-body-md text-on-surface" />
          {note === null ? null : <span className="text-label-md text-outline">{note}</span>}
        </span>
        <span className="shrink-0 text-label-md text-on-surface-variant">{formatDurationMinutes(item.durationMinutes)}</span>
      </div>
      <Button
        type="button"
        aria-label={`Add ${title} to the schedule`}
        className={`${SECONDARY_BUTTON_CLASS_NAME} h-control-sm px-3`}
        onClick={() => onAddToSchedule(item)}
      >
        <MaterialIcon size="sm" name="add" className="text-primary" />
        Add
      </Button>
    </li>
  )
}

function buildSetupItem(setup: ShotSetup, shotsInSetup: Shot[]): PaletteDragItem {
  return {
    paletteKind: "setup",
    shotId: null,
    shotSetupId: setup.shot_setup_id,
    durationMinutes: defaultDurationOfSetupBlock(shotsInSetup),
    label: `Setup ${setup.setup_name}`,
  }
}

function buildShotItem(shot: Shot): PaletteDragItem {
  return {
    paletteKind: "shot",
    shotId: shot.shot_id,
    shotSetupId: null,
    durationMinutes: DEFAULT_SHOT_BLOCK_MINUTES,
    label: shot.title,
  }
}

// The things on the shot list that are not on the schedule yet. A setup is
// scheduled as a whole: its row adds one bar with all of its shots in it, 5
// minutes each one after another, and the person then stretches the shots on the
// chart. So the shots of a setup are not listed on their own. Shots that are in
// no setup are listed one by one, because each has to be placed by itself. A setup
// that already has a block is left out, and so is a shot that already has one. The
// count in the heading is the number of rows. The shot list's creative data is
// read here and never changed.
export function UnscheduledPalette({ shotList, entries, onStartPaletteDrag, onAddToSchedule }: UnscheduledPaletteProps) {
  const layout = buildShotListLayout(shotList)
  const scheduledShotIds = new Set(
    entries
      .filter((entry) => entry.timeline_status !== "removed" && entry.shot_id !== null)
      .map((entry) => entry.shot_id),
  )
  const unscheduledSetupGroups = layout.locationRuns
    .flatMap((locationRun) => locationRun.setupGroups)
    .filter(
      (setupGroup) =>
        setupGroup.setup !== null && findBlockOfSetup(setupGroup.setup.shot_setup_id, entries) === null,
    )
  const unscheduledUnassignedShots = layout.unassignedShots.filter((shot) => !scheduledShotIds.has(shot.shot_id))
  const itemCount = unscheduledSetupGroups.length + unscheduledUnassignedShots.length

  if (itemCount === 0) {
    return (
      <section aria-label="Not on the schedule yet" className="rounded-shape-md border border-dashed border-surface-container-high px-6 py-4 text-body-md text-on-surface-variant">
        Every setup and shot on your shot list is on the schedule.
      </section>
    )
  }

  return (
    <section
      aria-label="Not on the schedule yet"
      className="flex flex-col gap-3 rounded-shape-md border border-surface-container-high/60 bg-surface-container-low p-4 shadow-raised"
    >
      <div>
        <h3 className="eyebrow-label">
          Not scheduled · {itemCount}
        </h3>
        <p className="text-body-md text-on-surface-variant">
          Drag a setup onto the chart, or press Add, and its shots come with it, 5 minutes each. It lands in the row of
          its location. Then stretch the shots on the chart. A shot that is in no setup is placed on its own.
        </p>
      </div>
      <ul className="flex flex-col gap-2">
        {unscheduledSetupGroups.map((setupGroup) => {
          const setup = setupGroup.setup
          if (setup === null) {
            return null
          }
          const setupPosition = shotList.setups.findIndex((candidate) => candidate.shot_setup_id === setup.shot_setup_id)
          const shotCount = setupGroup.shots.length
          return (
            <PaletteRow
              key={setup.shot_setup_id}
              item={buildSetupItem(setup, setupGroup.shots)}
              iconName={SETUP_FOLDER_ICON_NAME}
              iconClassName={entryKindBlockClassNames.shot_setup}
              title={`Setup ${letterForSetupPosition(setupPosition)} · ${setup.setup_name}`}
              note={`${shotCount} ${shotCount === 1 ? "shot" : "shots"}`}
              onStartPaletteDrag={onStartPaletteDrag}
              onAddToSchedule={onAddToSchedule}
            />
          )
        })}
        {unscheduledUnassignedShots.map((shot) => (
          <PaletteRow
            key={shot.shot_id}
            item={buildShotItem(shot)}
            iconName={entryKindIconNames.shot}
            iconClassName={entryKindBlockClassNames.shot}
            title={shot.title}
            note={`${formatShotNumber(layout.shotNumberById.get(shot.shot_id) ?? 0)} · no setup`}
            onStartPaletteDrag={onStartPaletteDrag}
            onAddToSchedule={onAddToSchedule}
          />
        ))}
      </ul>
    </section>
  )
}
