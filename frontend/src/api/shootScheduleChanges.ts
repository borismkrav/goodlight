import {
  formatLocation,
  formatShootWindowEndLabel,
  formatShootWindowStartLabel,
  shootDateLabelOf,
} from "./shootScheduleLabel.ts"
import type { ShootSchedule } from "./types.ts"

// One field of a schedule that differs between two versions, in the words the
// screen shows.
export type ShootScheduleChange = {
  label: string
  before: string
  after: string
}

const NOT_SET_LABEL = "Not set"

function labelOrNotSet(label: string | null): string {
  return label === null || label === "" ? NOT_SET_LABEL : label
}

// Lists what the user changed between the version a schedule was copied from
// and the edited one, so the confirmation shows what is different instead of
// asking the user to compare two summaries. A field with the same label in both
// is left out. The times carry their "(next day)" note, so a proposal that moves
// a 00:02 start from the shoot date to the night after it shows as a change.
export function describeScheduleChanges(
  previousSchedule: ShootSchedule,
  currentSchedule: ShootSchedule,
): ShootScheduleChange[] {
  const candidateChanges: ShootScheduleChange[] = [
    {
      label: "Subject",
      before: labelOrNotSet(previousSchedule.subject),
      after: labelOrNotSet(currentSchedule.subject),
    },
    {
      label: "Location",
      before: labelOrNotSet(formatLocation(previousSchedule)),
      after: labelOrNotSet(formatLocation(currentSchedule)),
    },
    {
      label: "Date",
      before: labelOrNotSet(shootDateLabelOf(previousSchedule)),
      after: labelOrNotSet(shootDateLabelOf(currentSchedule)),
    },
    {
      label: "Start time",
      before: labelOrNotSet(formatShootWindowStartLabel(previousSchedule)),
      after: labelOrNotSet(formatShootWindowStartLabel(currentSchedule)),
    },
    {
      label: "End time",
      before: labelOrNotSet(formatShootWindowEndLabel(previousSchedule)),
      after: labelOrNotSet(formatShootWindowEndLabel(currentSchedule)),
    },
  ]
  return candidateChanges.filter((candidateChange) => candidateChange.before !== candidateChange.after)
}
