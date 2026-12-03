import { Link } from "react-router-dom"
import { formatShootWindowLabel } from "../../api/shootScheduleLabel.ts"
import type { SameDayPlan } from "../../api/types.ts"
import { relationOfSameDayWindows, sameDayHeadlineFor, type SameDayRelation } from "../../schedule/sameDayOverlap.ts"
import type { ShootWindowClockTimes } from "../../schedule/scheduleMinutes.ts"
import { MaterialIcon } from "../MaterialIcon.tsx"

const RELATION_LABELS: Record<SameDayRelation, string | null> = {
  overlaps: "overlaps this shoot",
  separate: "does not overlap",
  unknown: null,
}

// "Rooftops, 16:00 – 18:00", or just the name when the other plan has no time yet.
function sameDayPlanLabelOf(sameDayPlan: SameDayPlan): string {
  const timeLabel = formatShootWindowLabel(sameDayPlan)
  return timeLabel === null ? sameDayPlan.plan_name : `${sameDayPlan.plan_name}, ${timeLabel}`
}

type SameDayPlansNoticeProps = {
  sameDayPlans: SameDayPlan[]
  // The times of the plan the notice is shown for, used to say whether each
  // other shoot overlaps it or sits apart from it. Null when the plan has no
  // schedule yet.
  ownWindow: ShootWindowClockTimes | null
  className?: string
}

// A warning that the day is already booked, with a link to each other shoot on
// it. When both plans have times it says whether each one overlaps this shoot or
// is at a different time; when a time is missing it says only that the day is
// taken (`relationOfSameDayWindows`). It only informs: two shoots on one day can
// be intended, so nothing is blocked. It draws nothing when the day is free.
export function SameDayPlansNotice({ sameDayPlans, ownWindow, className = "" }: SameDayPlansNoticeProps) {
  if (sameDayPlans.length === 0) {
    return null
  }
  const relations = sameDayPlans.map((sameDayPlan) => relationOfSameDayWindows(ownWindow, sameDayPlan))
  return (
    <div
      role="status"
      className={`flex items-start gap-3 rounded-shape-sm border border-secondary/30 bg-secondary/10 px-4 py-3 text-body-md text-on-surface ${className}`}
    >
      <MaterialIcon size="md" name="event_busy" className="shrink-0 text-secondary" />
      <div className="min-w-0">
        <p className="font-medium">{sameDayHeadlineFor(relations)}</p>
        <ul className="mt-1 text-on-surface-variant">
          {sameDayPlans.map((sameDayPlan, planIndex) => {
            const relationLabel = RELATION_LABELS[relations[planIndex]]
            return (
              <li key={sameDayPlan.plan_id}>
                <Link to={`/plans/${sameDayPlan.plan_id}`} className="text-primary hover:underline">
                  {sameDayPlanLabelOf(sameDayPlan)}
                </Link>
                {relationLabel === null ? null : ` · ${relationLabel}`}
              </li>
            )
          })}
        </ul>
      </div>
    </div>
  )
}
