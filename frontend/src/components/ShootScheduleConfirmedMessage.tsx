import { formatLocation, shootDateLabelOf } from "../api/shootScheduleLabel.ts"
import type { ShootSchedule } from "../api/types.ts"
import { shootWindowMinuteRange } from "../schedule/scheduleMinutes.ts"
import { FactChip, ShootWindowStrip } from "./ShootScheduleConfirmationCard.tsx"
import { GoToPlanButton } from "./GoToPlanButton.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"

// The session turn stored when the user confirms the shoot schedule. It draws the
// copy of the schedule saved on that turn, so the session keeps showing what was
// confirmed even if the plan's schedule change later.

type ShootScheduleConfirmedMessageProps = {
  shootSchedule: ShootSchedule
  // The plan the "Go to Plan" button opens. The button stays after it is
  // pressed. Omit it in a session with no plan, so no button is drawn.
  planIdToOpen?: string
}

export function ShootScheduleConfirmedMessage({ shootSchedule, planIdToOpen }: ShootScheduleConfirmedMessageProps) {
  const shootWindow = shootWindowMinuteRange(shootSchedule)
  const shootDateLabel = shootDateLabelOf(shootSchedule)

  return (
    <div className="@container flex flex-col gap-4">
      <div className="flex items-center gap-2 text-label-lg font-semibold text-primary">
        <MaterialIcon size="md" name="check_circle" />
        <span>Shoot schedule confirmed</span>
      </div>
      {shootWindow !== null ? <ShootWindowStrip shootWindow={shootWindow} /> : null}
      <div className="grid grid-cols-1 gap-3 @lg:grid-cols-3">
        <FactChip iconName="photo_camera" label="Subject" value={shootSchedule.subject} />
        <FactChip iconName="location_on" label="Location" value={formatLocation(shootSchedule)} />
        <FactChip iconName="calendar_today" label="Date" value={shootDateLabel} />
      </div>
      {planIdToOpen !== undefined ? (
        <div className="flex justify-end">
          <GoToPlanButton planId={planIdToOpen} isProminent />
        </div>
      ) : null}
    </div>
  )
}
