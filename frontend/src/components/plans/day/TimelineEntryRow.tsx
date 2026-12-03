import type { TimelineEntry } from "../../../api/timelineTypes.ts"
import { formatMinuteRange } from "../../../schedule/scheduleMinutes.ts"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { PlanItemCard, RowIconButton, SuggestionButtons } from "../PlanItemParts.tsx"
import { entryKindBlockClassNames, entryKindIconNames, entryKindLabels } from "./dayLabels.ts"

type TimelineEntryRowProps = {
  timelineEntry: TimelineEntry
  // The shot's title, the setup's name, or the activity's title.
  displayName: string
  // The chart row the block is in: its location's name, "No location", or
  // "Production".
  rowName: string
  // Open the block on the chart and in its edit panel.
  onShowOnChart: () => void
  onAccept: () => void
  // Dismiss the suggestion.
  onDismiss: () => void
}

// One block Claude suggested, as a dashed row waiting for an answer: its time
// range, a kind icon, its name, and its row. Accept puts it on the schedule,
// Dismiss drops it. The block also shows dashed on the chart, so the person can
// see where it would land before answering.
export function TimelineEntryRow({
  timelineEntry,
  displayName,
  rowName,
  onShowOnChart,
  onAccept,
  onDismiss,
}: TimelineEntryRowProps) {
  return (
    <PlanItemCard isSuggestion className="flex flex-wrap items-center gap-4 p-3">
      <span className="w-28 shrink-0 font-mono text-body-md font-medium text-on-surface-variant">
        {formatMinuteRange(timelineEntry.start_minute_of_shoot_day, timelineEntry.end_minute_of_shoot_day)}
      </span>
      <div
        className={`flex size-control-md shrink-0 items-center justify-center rounded-shape-sm border ${entryKindBlockClassNames[timelineEntry.entry_kind]}`}
      >
        <MaterialIcon size="md" name={entryKindIconNames[timelineEntry.entry_kind]} />
      </div>
      <div className="flex min-w-0 flex-1 flex-col">
        <TruncatedText as="div" text={displayName} className="text-title-md font-semibold text-on-surface" />
        <span className="text-label-md text-outline">
          {entryKindLabels[timelineEntry.entry_kind]} · {rowName}
        </span>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        <RowIconButton
          label="Show on the chart"
          ariaLabel={`Show ${displayName} on the chart`}
          iconName="visibility"
          onPress={onShowOnChart}
        />
        <SuggestionButtons onAccept={onAccept} onDismiss={onDismiss} />
      </div>
    </PlanItemCard>
  )
}
