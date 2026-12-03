import { dayNumberClassName } from "./dayNumberStyle.ts"
import { monthNamesOf, weekdayNamesFromMonday } from "../../../dateFormat.ts"
import { isoDateOf, weeksOfMonth } from "./calendarDates.ts"
import type { CalendarEntry } from "./calendarPlans.ts"
import { Button } from "../../Button.tsx"

type CalendarYearViewProps = {
  year: number
  todayIsoDate: string
  entriesByIsoDate: Map<string, CalendarEntry[]>
  onOpenMonth: (monthIndex: number) => void
  onOpenWeekOf: (date: Date) => void
}

function shootCountLabel(shootCount: number): string {
  return `${shootCount} ${shootCount === 1 ? "shoot" : "shoots"}`
}

// Twelve small month calendars. Days with a plan are bold, today is an amber
// circle, and the month name opens that month. The count in each header is the
// number of plans dated inside that month.
export function CalendarYearView({
  year,
  todayIsoDate,
  entriesByIsoDate,
  onOpenMonth,
  onOpenWeekOf,
}: CalendarYearViewProps) {
  const todayMonthIsoPrefix = todayIsoDate.slice(0, 7)
  const monthNames = monthNamesOf()
  const weekdayInitials = weekdayNamesFromMonday("narrow")
  return (
    <div className="layout-grid w-full *:col-span-4 page-expanded:*:col-span-3">
      {monthNames.map((monthName, monthIndex) => {
        const weeks = weeksOfMonth(year, monthIndex)
        const monthIsoPrefix = `${year}-${String(monthIndex + 1).padStart(2, "0")}`
        const isCurrentMonth = monthIsoPrefix === todayMonthIsoPrefix
        let shootCount = 0
        for (const [isoDate, dayEntries] of entriesByIsoDate) {
          if (isoDate.startsWith(monthIsoPrefix)) {
            shootCount += dayEntries.length
          }
        }
        const cardClassName = isCurrentMonth
          ? "border-2 border-primary"
          : "border border-surface-container-high/60 hover:border-surface-container-high"
        return (
          <div key={monthName} className={`flex flex-col rounded-shape-md p-4 transition-colors ${cardClassName}`}>
            <div className="mb-2 flex items-center justify-between border-b border-surface-container-high/50 pb-2">
              <Button
                type="button"
                className={`cursor-pointer font-semibold hover:text-primary ${isCurrentMonth ? "text-primary" : "text-on-surface"}`}
                onClick={() => onOpenMonth(monthIndex)}
              >
                {monthName}
              </Button>
              <span className={`text-label-md ${shootCount > 0 ? "rounded-full bg-surface-container-high px-2 py-1 text-primary" : "text-outline"}`}>
                {shootCountLabel(shootCount)}
              </span>
            </div>
            <div className="mb-1 grid grid-cols-7 text-center text-body-sm text-outline/70 select-none">
              {weekdayInitials.map((weekdayInitial, weekdayIndex) => (
                <span key={weekdayIndex}>{weekdayInitial}</span>
              ))}
            </div>
            <div className="grid grid-cols-7 gap-y-1 text-center text-label-md">
              {weeks.flat().map((day) => {
                const isoDate = isoDateOf(day)
                if (day.getMonth() !== monthIndex) {
                  return (
                    <span key={isoDate} className="text-outline/25">
                      {day.getDate()}
                    </span>
                  )
                }
                const hasPlans = (entriesByIsoDate.get(isoDate)?.length ?? 0) > 0
                const isToday = isoDate === todayIsoDate
                const dayClassName = dayNumberClassName({ isToday, hasShoots: hasPlans, sizeClassName: "h-5 w-5" })
                return hasPlans || isToday ? (
                  <Button
                    key={isoDate}
                    type="button"
                    aria-label={`Open the week of ${isoDate}`}
                    className={`mx-auto cursor-pointer ${dayClassName}`}
                    onClick={() => onOpenWeekOf(day)}
                  >
                    {day.getDate()}
                  </Button>
                ) : (
                  <span key={isoDate} className="text-outline">
                    {day.getDate()}
                  </span>
                )
              })}
            </div>
          </div>
        )
      })}
    </div>
  )
}
