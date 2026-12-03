import { useId, useState, type FormEvent } from "react"
import type { TimelineActivityKind, TimelineEntry } from "../../../api/timelineTypes.ts"
import { TEXT_INPUT_CLASS_NAME, textInputBoxClassName } from "../../../pages/settings/settingsTextInputClassNames.ts"
import {
  DEFAULT_BLOCK_MINUTES,
  MINUTES_IN_SCHEDULE,
  SCHEDULE_STEP_MINUTES,
  clockTextOfMinute,
  formatDurationMinutes,
  minuteOfClockTextInWindow,
  type MinuteRange,
} from "../../../schedule/scheduleMinutes.ts"
import { DropdownSelect, type DropdownSelectChoice } from "../../DropdownSelect.tsx"
import { TimeField } from "../../TimeField.tsx"
import { ToggleSwitch } from "../../ToggleSwitch.tsx"
import { activityKindsInDayOrder, entryKindLabels } from "./dayLabels.ts"
import { TimelineEntryFormActions, TimelineEntryPopoverHeader } from "./TimelineEntryFormParts.tsx"
import { useConfirmedSave } from "../../../hooks/useConfirmedSave.ts"

// What the form hands back when it is saved. The times are minutes counted from
// midnight on the shoot date. The Shoot Day tab compares them with the stored
// block to decide what changed.
export type TimelineFormValues = {
  title: string
  entryKind: TimelineActivityKind
  startMinute: number
  endMinute: number
  isLocked: boolean
}

type TimelineEntryFormProps = {
  // The block being edited, or null when the form adds a new activity.
  editedEntry: TimelineEntry | null
  // The name of the edited block as the chart shows it, such as a shot's title.
  editedBlockName: string
  // The confirmed shoot window, which decides what a clock time after midnight
  // means on a night shoot.
  shootWindow: MinuteRange | null
  // Where a new activity starts, such as the start of the shoot window.
  newBlockStartMinute: number
  // True for a setup block that has shots: its end is the end of its last shot,
  // so the Ends field is read-only and changing Starts moves the whole setup.
  isEndSetByShots: boolean
  // True for a shot block whose setup is on the schedule: it cannot be
  // unscheduled alone, so the form has no Unschedule.
  isShotOfScheduledSetup: boolean
  // True when the form is drawn inside the popover next to a block on the chart:
  // it has no card of its own, a header with a close button and an options menu,
  // and a Cancel and Save row. False draws the form as a card under the chart.
  isInPopover: boolean
  // Sends the block. Resolves true when it was saved, so the form can close.
  onSave: (formValues: TimelineFormValues) => Promise<boolean>
  // Unschedules the edited block, or removes an activity. The shot or setup it
  // stood for stays on the shot list.
  onUnschedule: () => void
  onCancel: () => void
}

const activityKindChoices: DropdownSelectChoice<TimelineActivityKind>[] = activityKindsInDayOrder.map(
  (activityKind) => ({ value: activityKind, label: entryKindLabels[activityKind] }),
)

// The form behind the Timeline tab's Add activity button and the popover that
// opens from a block. It is the precise, keyboard-friendly way to place a block:
// two time fields for the start and the end (the shoot city's clock) and a lock.
// An activity also has a title and a kind. A shot or setup block shows the name
// of what it stands for, which is edited on the Shots tab. The form has no row
// field: the row of a block is the location of its setup on the Shots tab, so a
// block is moved to another row there. A setup block that has shots takes its end
// from them, and a shot of a scheduled setup cannot be unscheduled alone. A
// shot's times step in whole minutes and every other block's in 5 minutes. Saving the times
// goes through the same "Ripple shots" rule as a drag. In the popover, Unschedule
// or Remove is in the options menu of the header; in the card under the chart it is a button in the last row.
export function TimelineEntryForm({
  editedEntry,
  editedBlockName,
  shootWindow,
  newBlockStartMinute,
  isEndSetByShots,
  isShotOfScheduledSetup,
  isInPopover,
  onSave,
  onUnschedule,
  onCancel,
}: TimelineEntryFormProps) {
  const formId = useId()
  const storedStartMinute = editedEntry === null ? newBlockStartMinute : editedEntry.start_minute_of_shoot_day
  const storedEndMinute =
    editedEntry === null ? newBlockStartMinute + DEFAULT_BLOCK_MINUTES : editedEntry.end_minute_of_shoot_day
  const isActivity = editedEntry === null || !["shot", "shot_setup"].includes(editedEntry.entry_kind)
  const timeMinuteStep = editedEntry !== null && editedEntry.entry_kind === "shot" ? 1 : SCHEDULE_STEP_MINUTES

  const [title, setTitle] = useState(editedEntry?.title ?? "")
  const [activityKind, setActivityKind] = useState<TimelineActivityKind>(
    editedEntry !== null && isActivity ? (editedEntry.entry_kind as TimelineActivityKind) : "other",
  )
  const [startText, setStartText] = useState(clockTextOfMinute(storedStartMinute))
  const [endText, setEndText] = useState(clockTextOfMinute(storedEndMinute))
  const [isLocked, setIsLocked] = useState(editedEntry?.is_locked ?? false)
  const { isSaving, save } = useConfirmedSave({ onSaved: onCancel })

  // A time the person did not touch keeps the minute it had. Reading the clock
  // text back would lose it when a block already runs past midnight on a plan
  // whose window does not.
  const startMinute =
    startText === clockTextOfMinute(storedStartMinute)
      ? storedStartMinute
      : minuteOfClockTextInWindow(startText, shootWindow)
  // A setup block that has shots keeps the length its shots give it: moving the
  // start moves the whole setup.
  const endMinute = isEndSetByShots
    ? startMinute + (storedEndMinute - storedStartMinute)
    : endText === clockTextOfMinute(storedEndMinute)
      ? storedEndMinute
      : minuteOfClockTextInWindow(endText, shootWindow)
  const hasBothTimes = startText !== "" && endText !== ""
  const endsAfterStart = hasBothTimes && endMinute > startMinute
  const endsWithinSchedule = endMinute <= MINUTES_IN_SCHEDULE
  const canSubmit = hasBothTimes && endsAfterStart && endsWithinSchedule && (!isActivity || title.trim() !== "")
  const kindLabelId = `${formId}-kind`

  async function submitBlock(submitEvent: FormEvent) {
    submitEvent.preventDefault()
    if (!canSubmit) {
      return
    }
    await save(() =>
      onSave({
        title: title.trim(),
        entryKind: activityKind,
        startMinute,
        endMinute,
        isLocked,
      }),
    )
  }

  const unscheduleLabel = isActivity ? "Remove" : "Unschedule"
  const formClassName = isInPopover
    ? "flex flex-col gap-4"
    : "flex flex-col gap-4 rounded-shape-md border border-surface-container-high/60 bg-surface-container-low p-5 shadow-raised"
  // Inside the popover the fields stack in one column under a two-column row of
  // times. In the card they sit in a grid that widens with the page.
  const fieldGridClassName = isInPopover
    ? "grid grid-cols-2 gap-4"
    : "grid grid-cols-1 gap-4 page-medium:grid-cols-2"
  const fullRowClassName = isInPopover ? "col-span-2" : ""

  return (
    <form
      onSubmit={submitBlock}
      aria-label={editedEntry === null ? "Add an activity" : `Edit ${editedBlockName}`}
      className={formClassName}
    >
      {editedEntry === null ? null : isInPopover ? (
        <TimelineEntryPopoverHeader
          editedBlockName={editedBlockName}
          kindLabel={entryKindLabels[editedEntry.entry_kind]}
          unscheduleLabel={unscheduleLabel}
          onUnschedule={isShotOfScheduledSetup ? null : onUnschedule}
          onClose={onCancel}
        />
      ) : (
        <h3 className="text-title-md font-semibold text-on-surface">
          {editedBlockName}
          <span className="ml-2 eyebrow-label">
            {entryKindLabels[editedEntry.entry_kind]}
          </span>
        </h3>
      )}
      <div className={fieldGridClassName}>
        {isActivity ? (
          <>
            <label className={`flex flex-col gap-2 ${fullRowClassName}`}>
              <span className="eyebrow-label">Activity</span>
              <div className={textInputBoxClassName()}>
                <input
                  type="text"
                  value={title}
                  maxLength={120}
                  placeholder="Arrive and scout the pier"
                  className={TEXT_INPUT_CLASS_NAME}
                  onChange={(changeEvent) => setTitle(changeEvent.target.value)}
                />
              </div>
            </label>
            <div className={`flex flex-col gap-2 ${fullRowClassName}`}>
              <span id={kindLabelId} className="eyebrow-label">
                Kind
              </span>
              <DropdownSelect
                labelId={kindLabelId}
                choices={activityKindChoices}
                selectedValue={activityKind}
                onSelect={setActivityKind}
                widthClassName="w-full"
              />
            </div>
          </>
        ) : null}
        <div className="flex flex-col gap-2">
          <span className="eyebrow-label">Starts</span>
          <TimeField ariaLabel="Starts" value={startText} onChange={setStartText} minuteStep={timeMinuteStep} />
        </div>
        <div className="flex flex-col gap-2">
          <span className="eyebrow-label">Ends</span>
          <TimeField
            ariaLabel="Ends"
            value={isEndSetByShots ? clockTextOfMinute(endMinute) : endText}
            onChange={setEndText}
            minuteStep={timeMinuteStep}
            isDisabled={isEndSetByShots}
          />
          {isEndSetByShots ? (
            <span className="text-body-sm text-on-surface-variant">Set by its shots. Change a shot to change it.</span>
          ) : null}
        </div>
        <div className={`flex items-center gap-3 ${isInPopover ? fullRowClassName : "self-end pb-2"}`}>
          <ToggleSwitch isOn={isLocked} label="Lock timing" onToggle={setIsLocked} />
          <span className="flex flex-col">
            <span className="text-body-md font-medium text-on-surface">Lock timing</span>
            <span className="text-body-sm text-on-surface-variant">Keep fixed during ripple edits</span>
          </span>
        </div>
      </div>
      {hasBothTimes ? (
        <p className="text-body-md text-on-surface-variant">
          Length: {endsAfterStart ? formatDurationMinutes(endMinute - startMinute) : "—"}
        </p>
      ) : null}
      {hasBothTimes && !endsAfterStart ? (
        <p role="alert" className="text-body-md text-error">
          A block must end after it starts.
        </p>
      ) : null}
      {endsAfterStart && !endsWithinSchedule ? (
        <p role="alert" className="text-body-md text-error">
          A block must end before the schedule ends, at the end of the day after the shoot date.
        </p>
      ) : null}
      <TimelineEntryFormActions
        isInPopover={isInPopover}
        isAdding={editedEntry === null}
        canSubmit={canSubmit && !isSaving}
        unscheduleLabel={unscheduleLabel}
        onUnschedule={isShotOfScheduledSetup ? null : onUnschedule}
        onCancel={onCancel}
      />
    </form>
  )
}
