import { CalendarPlanChip } from "./CalendarPlanChip.tsx"
import { dayNumberClassName } from "./dayNumberStyle.ts"
import { weekdayNamesFromMonday } from "../../../dateFormat.ts"
import { isoDateOf, weeksOfMonth } from "./calendarDates.ts"
import type { CalendarEntry } from "./calendarPlans.ts"
import { Button } from "../../Button.tsx"

const maxChipsPerDay = 2

type CalendarMonthViewProps = {
  year: number
  monthIndex: number
  todayIsoDate: string
  entriesByIsoDate: Map<string, CalendarEntry[]>
  onOpenPlan: (planId: string) => void
  onOpenWeekOf: (date: Date) => void
}

// The month grid: one square per day, Monday first. A square shows up to two plans
// and a "+N more" button for the rest; the day number opens that day's week.
export function CalendarMonthView({
  year,
  monthIndex,
  todayIsoDate,
  entriesByIsoDate,
  onOpenPlan,
  onOpenWeekOf,
}: CalendarMonthViewProps) {
  const weeks = weeksOfMonth(year, monthIndex)
  return (
    <div className="w-full overflow-hidden rounded-shape-md border border-surface-container-high/60">
      <div className="grid grid-cols-7 border-b border-surface-container-high eyebrow-label select-none">
        {weekdayNamesFromMonday("short").map((weekdayName) => (
          <div key={weekdayName} className="py-3 text-center font-medium">
            {weekdayName}
          </div>
        ))}
      </div>
      <div className="grid grid-cols-7">
        {weeks.flat().map((day) => {
          const isoDate = isoDateOf(day)
          const isInsideMonth = day.getMonth() === monthIndex
          const isToday = isoDate === todayIsoDate
          const dayEntries = entriesByIsoDate.get(isoDate) ?? []
          const shownEntries = dayEntries.slice(0, maxChipsPerDay)
          const hiddenEntryCount = dayEntries.length - shownEntries.length
          const dayClassName = isToday
            ? "bg-surface-container/60 ring-1 ring-primary/40"
            : isInsideMonth
              ? ""
              : "opacity-40"
          return (
            <div key={isoDate} className={`flex min-h-[124px] flex-col gap-2 border-r border-b border-surface-container-high p-2 [&:nth-child(7n)]:border-r-0 [&:nth-last-child(-n+7)]:border-b-0 ${dayClassName}`}>
              <Button
                type="button"
                aria-label={`Open the week of ${isoDate}`}
                className={`cursor-pointer self-start text-body-md ${dayNumberClassName({
                  isToday,
                  hasShoots: dayEntries.length > 0,
                  sizeClassName: "h-6 w-6",
                })}`}
                onClick={() => onOpenWeekOf(day)}
              >
                {day.getDate()}
              </Button>
              {shownEntries.map((entry) => (
                <CalendarPlanChip key={entry.plan.plan_id} entry={entry} onOpenPlan={onOpenPlan} />
              ))}
              {hiddenEntryCount > 0 ? (
                <Button
                  type="button"
                  className="cursor-pointer self-start text-body-sm text-outline hover:text-primary"
                  onClick={() => onOpenWeekOf(day)}
                >
                  +{hiddenEntryCount} more
                </Button>
              ) : null}
            </div>
          )
        })}
      </div>
    </div>
  )
}
