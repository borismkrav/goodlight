import { DayPicker, type ChevronProps, type Formatters } from "react-day-picker"
import { formatLocalDate, weekdayNamesFromMonday } from "../dateFormat.ts"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { dateOfIso, isoDateOf } from "./plans/calendar/calendarDates.ts"

type DatePickerProps = {
  // The picked day as "2026-10-09", or null when no day is picked yet.
  selectedDateIso: string | null
  // The first day that can be picked. Earlier days are drawn dimmed and cannot
  // be chosen, and the calendar cannot move to an earlier month.
  earliestSelectableDateIso?: string
  onSelectDate: (selectedDateIso: string) => void
}

const CHEVRON_ICON_NAME_BY_ORIENTATION: Record<NonNullable<ChevronProps["orientation"]>, string> = {
  left: "chevron_left",
  right: "chevron_right",
  up: "expand_less",
  down: "expand_more",
}

// The arrow in the month buttons, drawn with the app's icon font so it matches
// every other icon.
function CalendarChevron({ orientation = "down" }: ChevronProps) {
  return <MaterialIcon size="md" name={CHEVRON_ICON_NAME_BY_ORIENTATION[orientation]} />
}

// The month title and the weekday headings come from the shared date module, so
// the calendar writes them in the browser's language like every other date.
// `react-day-picker` alone would write them in English unless the app imported
// one of its locale files.
const CALENDAR_FORMATTERS: Partial<Formatters> = {
  formatCaption: (month) => formatLocalDate(month, "longMonthYear"),
  formatWeekdayName: (weekday) => weekdayNamesFromMonday("short")[(weekday.getDay() + 6) % 7],
}

// The look of the previous-month and next-month buttons, which are the same.
const MONTH_BUTTON_CLASS_NAME =
  "touch-target flex size-control-sm cursor-pointer items-center justify-center rounded-shape-sm text-on-surface-variant transition-colors duration-short ease-standard enabled:hover:bg-surface-container-high enabled:hover:text-on-surface disabled:cursor-not-allowed disabled:opacity-40"

// Each part of the calendar gets its look from the theme here. `react-day-picker`
// draws the markup and handles the keyboard and the months, and its own
// stylesheet is not imported, so every color, size, and corner comes from the
// tokens in `index.css` and follows the light and dark themes. A picked day, today,
// and a day that cannot be picked are modifier classes the library puts on the
// day cell, so the rules below style the button inside that cell. `touch-target`
// gives the small month and day buttons the 48px tap area on a touch screen.
const CALENDAR_CLASS_NAMES = {
  root: "w-fit",
  months: "relative flex flex-col",
  month: "flex flex-col gap-2",
  nav: "absolute inset-x-0 top-0 flex items-center justify-between",
  button_previous: MONTH_BUTTON_CLASS_NAME,
  button_next: MONTH_BUTTON_CLASS_NAME,
  month_caption: "flex h-control-sm items-center justify-center",
  caption_label: "text-label-lg font-semibold text-on-surface",
  month_grid: "border-separate border-spacing-1",
  weekday: "size-control-sm p-0 text-center eyebrow-label",
  day: "p-0 text-center",
  day_button:
    "touch-target size-control-sm cursor-pointer rounded-shape-sm text-body-md text-on-surface transition-colors duration-short ease-standard hover:bg-surface-container-high",
  selected: "[&>button]:bg-primary-container [&>button]:font-semibold [&>button]:text-on-primary-container [&>button]:hover:bg-primary-container",
  today: "[&>button]:ring-1 [&>button]:ring-primary-container/25",
  disabled: "[&>button]:cursor-not-allowed [&>button]:text-outline [&>button]:opacity-40 [&>button]:hover:bg-transparent",
  hidden: "invisible",
}

// A compact month calendar for picking one day, built on `react-day-picker`. It takes and
// returns the day as an ISO text such as "2026-10-09", the form a plan's
// `shoot_date` already has, so the caller never handles a `Date` or a timezone.
// Clicking the picked day again keeps it picked, so the person cannot clear it.
// Weeks start on Monday, as in the plan calendar.
//
// Use it like
// `<DatePicker selectedDateIso={shootDate} earliestSelectableDateIso={todayIso} onSelectDate={saveDate} />`.
export function DatePicker({ selectedDateIso, earliestSelectableDateIso, onSelectDate }: DatePickerProps) {
  const selectedDate = selectedDateIso === null ? undefined : dateOfIso(selectedDateIso)
  const earliestSelectableDate =
    earliestSelectableDateIso === undefined ? undefined : dateOfIso(earliestSelectableDateIso)

  return (
    <DayPicker
      mode="single"
      required
      selected={selectedDate}
      onSelect={(pickedDate) => onSelectDate(isoDateOf(pickedDate))}
      defaultMonth={selectedDate ?? earliestSelectableDate}
      startMonth={earliestSelectableDate}
      disabled={earliestSelectableDate === undefined ? undefined : { before: earliestSelectableDate }}
      weekStartsOn={1}
      formatters={CALENDAR_FORMATTERS}
      classNames={CALENDAR_CLASS_NAMES}
      components={{ Chevron: CalendarChevron }}
    />
  )
}
