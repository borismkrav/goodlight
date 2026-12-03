import { statusChipClassByPlanListStatus } from "../planListParts.tsx"
import { planListStatusOf, statusLabelFor } from "../planStatusLabels.ts"
import { CalendarPlanChip } from "./CalendarPlanChip.tsx"
import { dayNumberClassName } from "./dayNumberStyle.ts"
import { weekdayNamesFromMonday } from "../../../dateFormat.ts"
import { daysOfWeek, isoDateOf } from "./calendarDates.ts"
import {
  calendarToneOf,
  hasClockWindow,
  positionOverlappingEntries,
  type CalendarEntry,
} from "./calendarPlans.ts"
import { Button } from "../../Button.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"

const hourHeightPx = 40
const defaultFirstHour = 8
const defaultLastHour = 22

type CalendarWeekViewProps = {
  dateInWeek: Date
  todayIsoDate: string
  entriesByIsoDate: Map<string, CalendarEntry[]>
  onOpenPlan: (planId: string) => void
}

// The hour range shown. It starts at 08:00 and ends at 22:00, and grows when a plan
// of the week starts earlier or ends later, so no plan falls off the grid.
function visibleHourRange(weekEntries: CalendarEntry[]): { firstHour: number; lastHour: number } {
  let firstHour = defaultFirstHour
  let lastHour = defaultLastHour
  for (const entry of weekEntries.filter(hasClockWindow)) {
    firstHour = Math.min(firstHour, Math.floor((entry.startMinutes as number) / 60))
    lastHour = Math.max(lastHour, Math.ceil((entry.endMinutes as number) / 60))
  }
  return { firstHour, lastHour }
}

function hourLabel(hour: number): string {
  return `${String(hour).padStart(2, "0")}:00`
}

// One plan block on the hour grid. It shows only the plan name and stage, because
// where the block sits already says when the shoot is.
function WeekPlanBlock({
  entry,
  firstHour,
  columnIndex,
  columnCount,
  onOpenPlan,
}: {
  entry: CalendarEntry
  firstHour: number
  columnIndex: number
  columnCount: number
  onOpenPlan: (planId: string) => void
}) {
  const planListStatus = planListStatusOf(entry.plan)
  const tone = calendarToneOf(entry.plan)
  const topPx = ((entry.startMinutes as number) / 60 - firstHour) * hourHeightPx
  const heightPx = (((entry.endMinutes as number) - (entry.startMinutes as number)) / 60) * hourHeightPx
  const columnWidthPercent = 100 / columnCount
  return (
    <Button
      type="button"
      className={`group absolute layer-raised flex cursor-pointer flex-col gap-1 overflow-hidden rounded-shape-sm border bg-surface-container-low p-2 text-left shadow-raised transition-all hover:bg-surface-container ${tone.borderClassName}`}
      style={{
        top: topPx,
        height: heightPx,
        left: `calc(${columnIndex * columnWidthPercent}% + 6px)`,
        width: `calc(${columnWidthPercent}% - 12px)`,
      }}
      onClick={() => onOpenPlan(entry.plan.plan_id)}
    >
      <span className="flex items-center gap-2">
        <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${tone.dotClassName}`} />
        <TruncatedText
          text={entry.plan.plan_name}
          className="text-label-md text-on-surface group-hover:text-primary"
        />
      </span>
      <span className={`self-start rounded-shape-xs px-2 py-1 text-label-md ${statusChipClassByPlanListStatus[planListStatus]}`}>
        {statusLabelFor(planListStatus)}
      </span>
    </Button>
  )
}

// Seven day columns over an hour grid. A plan with a start and an end time is a block
// at that place on its day. A plan with a day but no clock window cannot be placed on
// the grid, so it goes in the "All day" row above it instead of getting an invented time.
export function CalendarWeekView({ dateInWeek, todayIsoDate, entriesByIsoDate, onOpenPlan }: CalendarWeekViewProps) {
  const weekDays = daysOfWeek(dateInWeek)
  const weekEntries = weekDays.flatMap((day) => entriesByIsoDate.get(isoDateOf(day)) ?? [])
  const { firstHour, lastHour } = visibleHourRange(weekEntries)
  const hours = Array.from({ length: lastHour - firstHour }, (_, hourOffset) => firstHour + hourOffset)
  const gridTemplateColumns = "68px repeat(7, minmax(0, 1fr))"
  const hasAllDayEntries = weekEntries.some((entry) => !hasClockWindow(entry))
  const weekdayNames = weekdayNamesFromMonday("short")
  return (
    <div className="w-full overflow-hidden rounded-shape-md border border-surface-container-high/60">
      <div className="grid border-b border-surface-container-high select-none" style={{ gridTemplateColumns }}>
        <div className="flex items-center justify-center border-r border-surface-container-high px-2 py-3 text-label-md text-outline">
          Time
        </div>
        {weekDays.map((day, dayIndex) => {
          const isToday = isoDateOf(day) === todayIsoDate
          return (
            <div
              key={dayIndex}
              className={`border-r border-surface-container-high/60 px-3 py-3 text-center last:border-r-0 ${isToday ? "bg-primary-container/10" : ""}`}
            >
              <div className={`text-label-md tracking-wider uppercase ${isToday ? "font-semibold text-primary" : "text-outline"}`}>
                {weekdayNames[dayIndex]}
              </div>
              <div
                className={`mt-1 text-body-md ${dayNumberClassName({
                  isToday,
                  hasShoots: (entriesByIsoDate.get(isoDateOf(day))?.length ?? 0) > 0,
                  sizeClassName: "h-6 w-6",
                })}`}
              >
                {day.getDate()}
              </div>
            </div>
          )
        })}
      </div>
      {hasAllDayEntries ? (
        <div className="grid border-b border-surface-container-high" style={{ gridTemplateColumns }}>
          <div className="border-r border-surface-container-high px-2 py-2 text-right text-label-md text-outline">All day</div>
          {weekDays.map((day) => (
            <div key={isoDateOf(day)} className="flex flex-col gap-1 border-r border-surface-container-high/40 p-1 last:border-r-0">
              {(entriesByIsoDate.get(isoDateOf(day)) ?? [])
                .filter((entry) => !hasClockWindow(entry))
                .map((entry) => (
                  <CalendarPlanChip key={entry.plan.plan_id} entry={entry} onOpenPlan={onOpenPlan} />
                ))}
            </div>
          ))}
        </div>
      ) : null}
      <div className="grid" style={{ gridTemplateColumns }}>
        <div className="border-r border-surface-container-high text-right text-label-md text-outline select-none">
          {hours.map((hour) => (
            <div key={hour} className="border-b border-surface-container-high/40 pt-1 pr-2" style={{ height: hourHeightPx }}>
              {hourLabel(hour)}
            </div>
          ))}
        </div>
        {weekDays.map((day) => {
          const isoDate = isoDateOf(day)
          const timedEntries = (entriesByIsoDate.get(isoDate) ?? []).filter(hasClockWindow)
          return (
            <div
              key={isoDate}
              className={`relative border-r border-surface-container-high/40 last:border-r-0 ${isoDate === todayIsoDate ? "bg-primary-container/[0.03]" : ""}`}
            >
              {hours.map((hour) => (
                <div key={hour} className="border-b border-surface-container-high/40" style={{ height: hourHeightPx }} />
              ))}
              {positionOverlappingEntries(timedEntries).map((positionedEntry) => (
                <WeekPlanBlock
                  key={positionedEntry.entry.plan.plan_id}
                  entry={positionedEntry.entry}
                  firstHour={firstHour}
                  columnIndex={positionedEntry.columnIndex}
                  columnCount={positionedEntry.columnCount}
                  onOpenPlan={onOpenPlan}
                />
              ))}
            </div>
          )
        })}
      </div>
    </div>
  )
}
