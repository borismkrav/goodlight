import type { TimelineEntry } from "../api/timelineTypes.ts"
import {
  MINUTES_IN_SCHEDULE,
  SCHEDULE_STEP_MINUTES,
  nextLongerShotDurationMinutes,
  nextShorterShotDurationMinutes,
} from "./scheduleMinutes.ts"
import type { EditedBlock } from "./timelineRipple.ts"

function nextShotDurationMinutes(durationMinutes: number, isLengthening: boolean): number {
  return isLengthening
    ? nextLongerShotDurationMinutes(durationMinutes)
    : nextShorterShotDurationMinutes(durationMinutes)
}

function nextBlockDurationMinutes(durationMinutes: number, isLengthening: boolean): number {
  const stepMinutes = isLengthening ? SCHEDULE_STEP_MINUTES : -SCHEDULE_STEP_MINUTES
  return Math.max(durationMinutes + stepMinutes, SCHEDULE_STEP_MINUTES)
}

// The keyboard way to move and resize a focused block, for people who do not use
// a pointer. Left and Right move the block by one step: 5 minutes, or 1 minute
// for a shot. Shift with Left or Right moves only the end, which shortens or
// lengthens the block by the same steps as a drag does: a shot's length goes up
// and down 1 minute until 10 minutes and 5 minutes above that, and another block's
// length goes up and down 5 minutes. A block never leaves the schedule and is
// never shorter than one step. A setup block that has shots has no length of its
// own, so Shift does nothing on it. The edit goes through the same "Ripple shots"
// rule as a drag. Any other key means nothing here, so the form and the buttons
// keep their own keys.
export function keyboardEditOf({
  key,
  shiftKey,
  entry,
  isEndSetByShots,
}: {
  key: string
  shiftKey: boolean
  entry: TimelineEntry
  // True for a setup block whose end is decided by its shots.
  isEndSetByShots: boolean
}): EditedBlock | null {
  if (key !== "ArrowLeft" && key !== "ArrowRight") {
    return null
  }
  const isShotBlock = entry.entry_kind === "shot"
  const isLengthening = key === "ArrowRight"
  const startMinute = entry.start_minute_of_shoot_day
  const endMinute = entry.end_minute_of_shoot_day
  const durationMinutes = endMinute - startMinute
  if (shiftKey) {
    if (isEndSetByShots) {
      return null
    }
    const newDurationMinutes = isShotBlock
      ? nextShotDurationMinutes(durationMinutes, isLengthening)
      : nextBlockDurationMinutes(durationMinutes, isLengthening)
    const newEndMinute = Math.min(startMinute + newDurationMinutes, MINUTES_IN_SCHEDULE)
    if (newEndMinute === endMinute) {
      return null
    }
    return {
      timelineEntryId: entry.timeline_entry_id,
      startMinute,
      endMinute: newEndMinute,
    }
  }
  const moveStepMinutes = isShotBlock ? 1 : SCHEDULE_STEP_MINUTES
  const stepMinutes = isLengthening ? moveStepMinutes : -moveStepMinutes
  const newStartMinute = Math.min(Math.max(startMinute + stepMinutes, 0), MINUTES_IN_SCHEDULE - durationMinutes)
  if (newStartMinute === startMinute) {
    return null
  }
  return {
    timelineEntryId: entry.timeline_entry_id,
    startMinute: newStartMinute,
    endMinute: newStartMinute + durationMinutes,
  }
}
