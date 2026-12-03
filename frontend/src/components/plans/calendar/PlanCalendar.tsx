import { useMemo, useState } from "react"
import type { PlanListItem } from "../../../api/types.ts"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { CalendarMonthView } from "./CalendarMonthView.tsx"
import { CalendarWeekView } from "./CalendarWeekView.tsx"
import { CalendarYearView } from "./CalendarYearView.tsx"
import { formatLocalDate } from "../../../dateFormat.ts"
import { addDays, addMonths, isoDateOf, todayDate, weekRangeLabel } from "./calendarDates.ts"
import { groupPlansByDay } from "./calendarPlans.ts"
import { Button } from "../../Button.tsx"

type CalendarGranularity = "year" | "month" | "week"

const granularityChoices: { granularity: CalendarGranularity; label: string }[] = [
  { granularity: "year", label: "Year" },
  { granularity: "month", label: "Month" },
  { granularity: "week", label: "Week" },
]

const arrowButtonClassName =
  "flex size-control-sm cursor-pointer items-center justify-center rounded-shape-sm text-on-surface-variant transition-colors hover:bg-surface-container hover:text-on-surface"

// The plan calendar: a Year, Month or Week view of the plans it is given. It shows
// the plans that have a `shoot_date` and leaves filtering (status, archived, past) to the
// page, so the calendar always agrees with the list and cards. The shown day and the
// granularity live here and start on today's month every time the calendar opens.
export function PlanCalendar({ plans, onOpenPlan }: { plans: PlanListItem[]; onOpenPlan: (planId: string) => void }) {
  const [granularity, setGranularity] = useState<CalendarGranularity>("month")
  const [shownDate, setShownDate] = useState(todayDate)
  const { entriesByIsoDate, undatedPlanCount } = useMemo(() => groupPlansByDay(plans), [plans])
  const todayIsoDate = isoDateOf(todayDate())

  function moveShownDate(direction: 1 | -1) {
    setShownDate((currentDate) => {
      if (granularity === "year") {
        return new Date(currentDate.getFullYear() + direction, 0, 1)
      }
      if (granularity === "month") {
        return addMonths(currentDate, direction)
      }
      return addDays(currentDate, 7 * direction)
    })
  }

  function openMonth(monthIndex: number) {
    setShownDate(new Date(shownDate.getFullYear(), monthIndex, 1))
    setGranularity("month")
  }

  function openWeekOf(date: Date) {
    setShownDate(date)
    setGranularity("week")
  }

  const periodLabel =
    granularity === "year"
      ? String(shownDate.getFullYear())
      : granularity === "month"
        ? formatLocalDate(shownDate, "longMonthYear")
        : weekRangeLabel(shownDate)
  const goToTodayLabel = granularity === "year" ? "This Year" : granularity === "month" ? "This Month" : "Today"

  return (
    <div className="mt-6 flex flex-col">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-shape-md border border-surface-container-high/60 bg-surface-container-low/70 px-4 py-3">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1">
            <Button type="button" aria-label="Previous" className={arrowButtonClassName} onClick={() => moveShownDate(-1)}>
              <MaterialIcon size="md" name="chevron_left" />
            </Button>
            <h2 className="min-w-40 text-center text-title-lg font-medium text-on-surface">{periodLabel}</h2>
            <Button type="button" aria-label="Next" className={arrowButtonClassName} onClick={() => moveShownDate(1)}>
              <MaterialIcon size="md" name="chevron_right" />
            </Button>
          </div>
          <Button
            type="button"
            className="h-control-sm cursor-pointer rounded-shape-sm bg-surface-container px-3 text-label-md font-medium text-on-surface transition-colors hover:bg-surface-container-high"
            onClick={() => setShownDate(todayDate())}
          >
            {goToTodayLabel}
          </Button>
        </div>
        <div className="flex items-center rounded-shape-sm border border-surface-container-high/60 bg-surface-container-lowest p-1">
          {granularityChoices.map((choice) => (
            <Button
              key={choice.granularity}
              type="button"
              aria-pressed={granularity === choice.granularity}
              className={`cursor-pointer rounded-shape-sm px-3 py-1 text-label-md font-medium transition-colors ${
                granularity === choice.granularity
                  ? "bg-primary-container/15 text-primary ring-1 ring-primary-container/25"
                  : "text-outline hover:text-on-surface"
              }`}
              onClick={() => setGranularity(choice.granularity)}
            >
              {choice.label}
            </Button>
          ))}
        </div>
      </div>
      {granularity === "year" ? (
        <CalendarYearView
          year={shownDate.getFullYear()}
          todayIsoDate={todayIsoDate}
          entriesByIsoDate={entriesByIsoDate}
          onOpenMonth={openMonth}
          onOpenWeekOf={openWeekOf}
        />
      ) : null}
      {granularity === "month" ? (
        <CalendarMonthView
          year={shownDate.getFullYear()}
          monthIndex={shownDate.getMonth()}
          todayIsoDate={todayIsoDate}
          entriesByIsoDate={entriesByIsoDate}
          onOpenPlan={onOpenPlan}
          onOpenWeekOf={openWeekOf}
        />
      ) : null}
      {granularity === "week" ? (
        <CalendarWeekView
          dateInWeek={shownDate}
          todayIsoDate={todayIsoDate}
          entriesByIsoDate={entriesByIsoDate}
          onOpenPlan={onOpenPlan}
        />
      ) : null}
      {undatedPlanCount > 0 ? (
        <p className="mt-3 text-body-md text-outline">
          {undatedPlanCount} {undatedPlanCount === 1 ? "plan has" : "plans have"} no shoot day yet, so{" "}
          {undatedPlanCount === 1 ? "it is" : "they are"} not on the calendar.
        </p>
      ) : null}
    </div>
  )
}
