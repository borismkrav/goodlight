import { useState } from "react"
import { Button } from "../Button.tsx"
import { ErrorMessage } from "../ErrorMessage.tsx"
import { HoverTooltip } from "../HoverTooltip.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { TimeField } from "../TimeField.tsx"
import { clockInputValueOf } from "../../schedule/scheduleMinutes.ts"

type ShootTimeInlineEditorProps = {
  // The plan's current start and end as "17:30:00", or null when it has none.
  windowStartLocal: string | null
  windowEndLocal: string | null
  // True when the stored start is on the day after the shoot date, read from the
  // plan the server last returned. A time the person types is on the shoot date
  // (the server resets the flag on this edit), so the editor says so.
  startsOnNextDay: boolean
  // True when the time follows a sun event, such as 30 minutes before golden
  // hour. Saving fixed clock times replaces that, and the check mark's tooltip
  // says so.
  followsTheSun: boolean
  isSaving: boolean
  saveErrorMessage: string | null
  // Called with the new "HH:MM" start and end when the person presses the check mark.
  onSave: (windowStartLocal: string, windowEndLocal: string) => void
  onCancel: () => void
}

// The tooltip of the check mark in each state it can be in.
function saveTooltipLabelOf({
  bothTimesAreFilled,
  timesDiffer,
  followsTheSun,
}: {
  bothTimesAreFilled: boolean
  timesDiffer: boolean
  followsTheSun: boolean
}): string {
  if (!bothTimesAreFilled) {
    return "Fill in the start and the end"
  }
  if (!timesDiffer) {
    return "The start and the end must be different"
  }
  if (followsTheSun) {
    return "Save. Fixed times replace following the sun"
  }
  return "Save the time"
}

// The Time fact's value, swapped in place for a start and an end `TimeField`
// and a check mark that saves them. It replaces the text the fact showed, so
// the strip does not grow a second window. The check mark is enabled once both
// times are complete, differ from each other, and differ from what is stored.
// An end that is earlier than the start is a shoot that runs past midnight,
// which the server accepts, so it is not blocked here. When the stored window
// starts after midnight on the next day, a note under the fields says that typed
// times are on the shoot date, because the fields show only clock times and
// saving them moves the start back to the shoot date. The note reads the plan's
// stored flag, so after a save it follows what the server returned. The x
// button and Escape close the editor without a change.
export function ShootTimeInlineEditor({
  windowStartLocal,
  windowEndLocal,
  startsOnNextDay,
  followsTheSun,
  isSaving,
  saveErrorMessage,
  onSave,
  onCancel,
}: ShootTimeInlineEditorProps) {
  const storedStartTime = clockInputValueOf(windowStartLocal ?? "")
  const storedEndTime = clockInputValueOf(windowEndLocal ?? "")
  const [startTime, setStartTime] = useState(storedStartTime)
  const [endTime, setEndTime] = useState(storedEndTime)

  const bothTimesAreFilled = startTime !== "" && endTime !== ""
  const timesDiffer = startTime !== endTime
  const timesChanged = startTime !== storedStartTime || endTime !== storedEndTime
  const canSave = bothTimesAreFilled && timesDiffer && timesChanged && !isSaving
  const saveLabel = saveTooltipLabelOf({ bothTimesAreFilled, timesDiffer, followsTheSun })

  return (
    <form
      aria-label="Change the shoot time"
      className="flex flex-col gap-2"
      onSubmit={(submitEvent) => {
        submitEvent.preventDefault()
        if (canSave) {
          onSave(startTime, endTime)
        }
      }}
      onKeyDown={(keyEvent) => {
        if (keyEvent.key === "Escape") {
          keyEvent.preventDefault()
          onCancel()
        }
      }}
    >
      <div className="flex flex-nowrap items-center gap-1 whitespace-nowrap">
        <TimeField ariaLabel="Start time" value={startTime} onChange={setStartTime} isDisabled={isSaving} isCompact />
        <span aria-hidden="true" className="text-body-md font-semibold text-on-surface">
          –
        </span>
        <TimeField ariaLabel="End time" value={endTime} onChange={setEndTime} isDisabled={isSaving} isCompact />
        <HoverTooltip label={saveLabel}>
          <Button
            type="submit"
            aria-label={saveLabel}
            disabled={!canSave}
            className="shrink-0 rounded-shape-xs p-1 text-primary transition-opacity duration-short hover:text-on-surface disabled:text-outline disabled:opacity-40"
          >
            <MaterialIcon size="sm" name={isSaving ? "progress_activity" : "check"} />
          </Button>
        </HoverTooltip>
        <HoverTooltip label="Cancel">
          <Button
            type="button"
            aria-label="Cancel"
            disabled={isSaving}
            className="shrink-0 rounded-shape-xs p-1 text-outline transition-colors duration-short hover:text-on-surface disabled:opacity-40"
            onClick={onCancel}
          >
            <MaterialIcon size="sm" name="close" />
          </Button>
        </HoverTooltip>
      </div>
      {startsOnNextDay ? (
        <p className="text-body-sm text-on-surface-variant">
          Now starts after midnight, the next day. Times you save here are on the shoot date.
        </p>
      ) : null}
      {saveErrorMessage ? <ErrorMessage message={saveErrorMessage} /> : null}
    </form>
  )
}
