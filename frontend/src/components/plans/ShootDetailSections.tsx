import type { ShootSchedule } from "../../api/types.ts"
import { Button } from "../Button.tsx"
import { CalendarPopover } from "../CalendarPopover.tsx"
import { HoverTooltip } from "../HoverTooltip.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { InlineNameInput } from "../PlanTitle.tsx"
import { TruncatedText } from "../TruncatedText.tsx"
import { isoDateOf, todayDate } from "./calendar/calendarDates.ts"
import { EnterLocationPopover } from "./EnterLocationPopover.tsx"
import { ShootTimeInlineEditor } from "./ShootTimeInlineEditor.tsx"
import type { ShootPlaceLines } from "./shootDetailLines.ts"

// The facts the person can change from the details card. The location is edited
// in the Enter location popover, not in place, because a new place also changes
// the city, the sun times, and the hero photos.
type EditableFactField = "location" | "subject" | "date" | "time"

const EDIT_LABEL_BY_FIELD: Record<EditableFactField, string> = {
  location: "Change the location",
  subject: "Change the subject",
  date: "Change the date",
  time: "Change the time",
}

const EYEBROW_CLASS_NAME = "eyebrow-label"

// The rule and the space under it that start every group after the first in a
// card or section, so the groups read as separate blocks.
const GROUP_DIVIDER_CLASS_NAME = "border-t border-surface-container-high pt-4"

// One fact of a group: an icon, the value, and its pencil. `relative` anchors the
// calendar, which opens under the fact it belongs to.
const FACT_ROW_CLASS_NAME = "group/fact relative flex items-center gap-3"

type FactEditButtonProps = {
  editableField: EditableFactField
  onPress: () => void
}

// The pencil that appears on a fact while the pointer is over it, the same
// button as the one beside the plan title.
function FactEditButton({ editableField, onPress }: FactEditButtonProps) {
  const editLabel = EDIT_LABEL_BY_FIELD[editableField]
  return (
    <HoverTooltip label={editLabel}>
      <Button
        type="button"
        aria-label={editLabel}
        className="shrink-0 rounded-shape-xs p-1 text-outline opacity-0 transition-opacity group-hover/fact:opacity-100 focus-visible:opacity-100 hover:text-on-surface"
        onClick={onPress}
      >
        <MaterialIcon size="sm" name="edit" />
      </Button>
    </HoverTooltip>
  )
}

type LocationSectionProps = {
  planId: string
  // Null when the plan names no place yet.
  placeLines: ShootPlaceLines | null
  // The Google Maps directions address, or null when there is no place to point at.
  directionsUrl: string | null
  isEditable: boolean
  isEnteringLocation: boolean
  onStartEnteringLocation: () => void
  onStopEnteringLocation: () => void
}

// The details card's content: the place's name, its address with one line for the
// street, one for the city, state and zip, and one for the country, the pencil that
// opens the Enter location popover, and the "Open directions" link. The link
// opens Google Maps in a new browser tab, so the plan page stays open.
export function LocationSection({
  planId,
  placeLines,
  directionsUrl,
  isEditable,
  isEnteringLocation,
  onStartEnteringLocation,
  onStopEnteringLocation,
}: LocationSectionProps) {
  return (
    <div className="group/fact relative flex flex-col gap-1">
      <div className={EYEBROW_CLASS_NAME}>Location</div>
      <div className="flex items-start gap-1">
        {placeLines === null ? (
          <div className="text-title-lg font-semibold text-on-surface-variant">No location yet</div>
        ) : (
          <TruncatedText
            as="div"
            text={placeLines.name}
            maxLines={2}
            className="min-w-0 text-title-lg font-semibold text-on-surface"
          />
        )}
        {isEditable ? <FactEditButton editableField="location" onPress={onStartEnteringLocation} /> : null}
      </div>
      {placeLines === null
        ? null
        : placeLines.addressLines.map((addressLine) => (
            <TruncatedText key={addressLine} as="div" text={addressLine} className="text-body-md text-on-surface-variant" />
          ))}
      {directionsUrl === null ? null : (
        <a
          href={directionsUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-2 inline-flex w-fit items-center gap-1 text-label-lg font-medium text-primary transition-colors hover:text-primary-fixed-dim"
        >
          <span>Open directions</span>
          <MaterialIcon size="sm" name="arrow_outward" />
        </a>
      )}
      {isEditable && isEnteringLocation ? (
        <EnterLocationPopover planId={planId} horizontalPositionClassName="right-0" onClose={onStopEnteringLocation} />
      ) : null}
    </div>
  )
}

type SubjectSectionProps = {
  subjectText: string
  isEditable: boolean
  isBeingEdited: boolean
  draftSubject: string
  onDraftSubjectChange: (draftSubject: string) => void
  onSave: () => void
  onCancel: () => void
  onStartEditing: () => void
}

// The shoot's subject, such as "male portrait", edited in place:
// pressing the pencil turns the text into a text field.
export function SubjectSection({
  subjectText,
  isEditable,
  isBeingEdited,
  draftSubject,
  onDraftSubjectChange,
  onSave,
  onCancel,
  onStartEditing,
}: SubjectSectionProps) {
  return (
    <div className={`group/fact flex flex-col gap-2 ${GROUP_DIVIDER_CLASS_NAME}`}>
      <div className={EYEBROW_CLASS_NAME}>Subject</div>
      {isBeingEdited ? (
        <InlineNameInput
          ariaLabel="Subject"
          className="text-body-md font-semibold"
          maxLength={200}
          draftName={draftSubject}
          onDraftNameChange={onDraftSubjectChange}
          onSave={onSave}
          onCancel={onCancel}
        />
      ) : (
        <div className="flex items-center gap-1">
          <TruncatedText as="div" text={subjectText} className="min-w-0 text-body-md font-semibold text-on-surface" />
          {isEditable ? <FactEditButton editableField="subject" onPress={onStartEditing} /> : null}
        </div>
      )}
    </div>
  )
}

type DateTimeSectionProps = {
  // Null when the schedule has no date, or no start time, yet. A null row is not drawn.
  dateLabel: string | null
  timeLabel: string | null
  shootSchedule: ShootSchedule
  isEditable: boolean
  openPanel: "date" | "time" | null
  isSaving: boolean
  saveErrorMessage: string | null
  onOpenPanel: (panel: "date" | "time") => void
  onClosePanel: () => void
  onSaveDate: (pickedDateIso: string) => void
  onSaveTime: (windowStartLocal: string, windowEndLocal: string) => void
}

// The date and the time of the shoot as two fact rows, one under the other. The
// date's pencil opens a calendar under the date. The time's pencil turns the
// time into a start and an end field with a check mark that saves them. Only one
// panel is open at a time.
export function DateTimeSection({
  dateLabel,
  timeLabel,
  shootSchedule,
  isEditable,
  openPanel,
  isSaving,
  saveErrorMessage,
  onOpenPanel,
  onClosePanel,
  onSaveDate,
  onSaveTime,
}: DateTimeSectionProps) {
  const isTimeBeingEdited = isEditable && openPanel === "time"
  const isDatePanelOpen = isEditable && openPanel === "date"
  return (
    <div className="flex flex-col gap-2">
      <div className={EYEBROW_CLASS_NAME}>Date &amp; time</div>
      {dateLabel === null ? null : (
        <div className={FACT_ROW_CLASS_NAME}>
          <MaterialIcon size="md" name="calendar_today" className="shrink-0 text-primary" />
          <TruncatedText as="div" text={dateLabel} className="min-w-0 text-body-md font-semibold text-on-surface" />
          {isEditable ? <FactEditButton editableField="date" onPress={() => onOpenPanel("date")} /> : null}
          {isDatePanelOpen ? (
            <CalendarPopover
              ariaLabel="Change the shoot date"
              selectedDateIso={shootSchedule.shoot_date}
              earliestSelectableDateIso={isoDateOf(todayDate())}
              isBusy={isSaving}
              errorMessage={saveErrorMessage}
              onPickDate={onSaveDate}
              onClose={onClosePanel}
            />
          ) : null}
        </div>
      )}
      {timeLabel === null ? null : (
        <div className={FACT_ROW_CLASS_NAME}>
          <MaterialIcon size="md" name="schedule" className="shrink-0 text-primary" />
          {isTimeBeingEdited ? (
            <ShootTimeInlineEditor
              windowStartLocal={shootSchedule.window_start_local}
              windowEndLocal={shootSchedule.window_end_local}
              startsOnNextDay={shootSchedule.window_starts_next_day}
              followsTheSun={shootSchedule.sun_window !== null}
              isSaving={isSaving}
              saveErrorMessage={saveErrorMessage}
              onSave={onSaveTime}
              onCancel={onClosePanel}
            />
          ) : (
            <>
              <TruncatedText as="div" text={timeLabel} className="min-w-0 text-body-md font-semibold text-on-surface" />
              {isEditable ? <FactEditButton editableField="time" onPress={() => onOpenPanel("time")} /> : null}
            </>
          )}
        </div>
      )}
    </div>
  )
}
