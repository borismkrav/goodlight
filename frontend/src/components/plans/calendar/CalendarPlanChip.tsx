import { statusChipClassByPlanListStatus } from "../planListParts.tsx"
import { planListStatusOf, statusLabelFor } from "../planStatusLabels.ts"
import { calendarToneOf, timeLabelOf, type CalendarEntry } from "./calendarPlans.ts"
import { Button } from "../../Button.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"

// A small plan card inside a month-view day square or the week's "All day" row. It
// shows the plan name, its stage, and the time text when the plan has one.
// Clicking opens the plan.
export function CalendarPlanChip({ entry, onOpenPlan }: { entry: CalendarEntry; onOpenPlan: (planId: string) => void }) {
  const planListStatus = planListStatusOf(entry.plan)
  const tone = calendarToneOf(entry.plan)
  const timeLabel = timeLabelOf(entry)
  return (
    <Button
      type="button"
      className={`group flex w-full cursor-pointer flex-col rounded-shape-sm border bg-surface-container-low p-2 text-left shadow-raised transition-all hover:bg-surface-container ${tone.borderClassName}`}
      onClick={() => onOpenPlan(entry.plan.plan_id)}
    >
      <span className="flex items-center gap-1">
        <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${tone.dotClassName}`} />
        <TruncatedText
          text={entry.plan.plan_name}
          className="text-label-md text-on-surface group-hover:text-primary"
        />
      </span>
      <span className="mt-1 flex items-center justify-between gap-1 text-body-sm text-outline">
        <TruncatedText text={timeLabel ?? ""} />
        <span className={`shrink-0 rounded-shape-xs px-1 text-label-md ${statusChipClassByPlanListStatus[planListStatus]}`}>
          {statusLabelFor(planListStatus)}
        </span>
      </span>
    </Button>
  )
}
