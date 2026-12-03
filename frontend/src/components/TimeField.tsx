import { useState } from "react"
import { textInputBoxClassName } from "../pages/settings/settingsTextInputClassNames.ts"
import {
  applyHourText,
  applyMinuteText,
  HOUR_OPTIONS,
  minuteOptionsFor,
  segmentsOfTimeValue,
  timeValueOfSegments,
  type TimeSegments,
} from "./timeFieldValue.ts"
import { TimeSegmentField } from "./TimeSegmentField.tsx"

type TimeFieldProps = {
  // Names the whole field for a screen reader, such as "Start time".
  ariaLabel: string
  // The time as 24-hour "HH:MM", the same form as `<input type="time">`, or ""
  // while no time is set.
  value: string
  // Called with the new "HH:MM" time once the hour and the minute are both
  // filled, and with "" when a box is cleared. A half-filled time is not reported.
  onChange: (timeValue: string) => void
  // The gap between the minutes the list offers. Any minute can still be typed.
  minuteStep?: number
  isDisabled?: boolean
  // True to drop the input box and show the time as plain text-sized digits with
  // an underline, for editing a time inside a line of facts.
  isCompact?: boolean
}

// A time of day on the 24-hour clock with two boxes: the hour (00 to 23) and the
// minute. Each box can be typed in or picked from its own list, which a native
// time input cannot do the same way in every browser. It takes and returns
// "HH:MM" text, so a form that held an `<input type="time">` can swap it in
// without changing its state.
//
// A time is only reported when both boxes are filled. Until then the boxes
// keep what the person entered, so picking the hour first and the minute second
// does not lose the hour. When `value` changes from outside, such as a form
// being reset, the boxes show the new time.
//
// Use it like `<TimeField ariaLabel="Start time" value={startTime} onChange={setStartTime} />`.
export function TimeField({ ariaLabel, value, onChange, minuteStep = 5, isDisabled = false, isCompact = false }: TimeFieldProps) {
  const [timeSegments, setTimeSegments] = useState<TimeSegments>(() => segmentsOfTimeValue(value))
  // The time the boxes were last in step with. When `value` differs from it, the
  // change came from outside, so the boxes are rebuilt from the new time.
  const [syncedValue, setSyncedValue] = useState(value)
  if (value !== syncedValue) {
    setSyncedValue(value)
    setTimeSegments(segmentsOfTimeValue(value))
  }

  function commitSegments(nextSegments: TimeSegments | null) {
    if (nextSegments === null) {
      return
    }
    setTimeSegments(nextSegments)
    const nextValue = timeValueOfSegments(nextSegments)
    if (nextValue !== syncedValue) {
      setSyncedValue(nextValue)
      onChange(nextValue)
    }
  }

  return (
    <div
      role="group"
      aria-label={ariaLabel}
      className={
        isCompact
          ? "flex w-fit items-center border-b border-primary"
          : `${textInputBoxClassName()} w-fit gap-1 px-3`
      }
    >
      <TimeSegmentField
        ariaLabel={`${ariaLabel}, hour`}
        text={timeSegments.hourText}
        options={HOUR_OPTIONS}
        widthClassName={isCompact ? "w-5" : "w-8"}
        isDisabled={isDisabled}
        isCompact={isCompact}
        onCommitText={(committedText) => commitSegments(applyHourText(timeSegments, committedText))}
      />
      <span aria-hidden="true" className={`${isCompact ? "text-body-md" : "text-body-lg"} text-outline`}>
        :
      </span>
      <TimeSegmentField
        ariaLabel={`${ariaLabel}, minute`}
        text={timeSegments.minuteText}
        options={minuteOptionsFor(minuteStep)}
        widthClassName={isCompact ? "w-5" : "w-8"}
        isDisabled={isDisabled}
        isCompact={isCompact}
        onCommitText={(committedText) => commitSegments(applyMinuteText(timeSegments, committedText))}
      />
    </div>
  )
}
