import { useLayoutEffect, useRef } from "react"
import { useCloseOnOutsidePointerDown } from "../hooks/useCloseOnOutsidePointerDown.ts"
import { useFocusScope } from "../hooks/useFocusScope.ts"
import { DatePicker } from "./DatePicker.tsx"
import { ErrorMessage } from "./ErrorMessage.tsx"

type CalendarPopoverProps = {
  // Names the popover for a screen reader, such as "Change the shoot date".
  ariaLabel: string
  // The picked day as "2026-10-09", or null when no day is picked yet.
  selectedDateIso: string | null
  // The first day that can be picked, as in `DatePicker`. Leave it out when any
  // day may be picked.
  earliestSelectableDateIso?: string
  // True while the pick is being saved. The calendar is dimmed and ignores clicks.
  isBusy?: boolean
  // Shown under the calendar when the pick could not be saved.
  errorMessage?: string | null
  // Which edge of the anchor the popover lines up with. "start" lines the left
  // edges up and the popover grows to the right. "end" lines the right edges up
  // and the popover grows to the left, for an anchor near the right edge of its
  // container.
  alignment?: "start" | "end"
  onPickDate: (pickedDateIso: string) => void
  onClose: () => void
}

// The small calendar that opens right under a date, shared by the plan's Date
// fact and the plans page's Filters menu so both calendars look and behave the
// same. The popover is positioned against its parent element, the anchor, which
// the caller makes `relative`; the anchor holds the date and the button that
// opened the popover. Picking a day calls `onPickDate` at once, so there is no
// confirm button. Escape, or a press anywhere outside the anchor, calls
// `onClose`. The caller decides what a pick does and whether the popover stays
// mounted, so the popover has no open state of its own.
//
// Use it like
// `{isOpen ? <CalendarPopover ariaLabel="Change the date" selectedDateIso={dateIso} onPickDate={saveDate} onClose={close} /> : null}`.
export function CalendarPopover({
  ariaLabel,
  selectedDateIso,
  earliestSelectableDateIso,
  isBusy = false,
  errorMessage = null,
  alignment = "start",
  onPickDate,
  onClose,
}: CalendarPopoverProps) {
  const popoverRef = useRef<HTMLDivElement>(null)
  const anchorRef = useRef<HTMLElement | null>(null)

  // The anchor is the popover's parent. It is read once the popover is in the
  // page, because the parent does not exist while the popover renders.
  useLayoutEffect(() => {
    anchorRef.current = popoverRef.current?.parentElement ?? null
  }, [])

  useCloseOnOutsidePointerDown({
    isActive: true,
    containerRefs: [anchorRef],
    onPointerDownOutside: onClose,
  })

  // Focus moves into the calendar when it opens, onto the day the calendar
  // would take focus on (the picked day, else today), so the arrow keys move
  // between days at once. Escape then reaches this popover's own handler below,
  // and focus goes back to the button that opened it.
  useFocusScope({ containerRef: popoverRef, isActive: true, initialFocusSelector: "button[tabindex='0']" })

  const alignmentClassName = alignment === "start" ? "left-0" : "right-0"

  return (
    <div
      ref={popoverRef}
      role="dialog"
      aria-label={ariaLabel}
      className={`absolute top-full ${alignmentClassName} layer-menu mt-2 flex w-max flex-col gap-2 rounded-shape-md border border-surface-container-high/60 bg-surface-container-high p-3 shadow-floating backdrop-blur-xl`}
      onKeyDown={(keyEvent) => {
        if (keyEvent.key === "Escape") {
          keyEvent.preventDefault()
          onClose()
        }
      }}
    >
      <div className={isBusy ? "pointer-events-none opacity-60" : ""}>
        <DatePicker
          selectedDateIso={selectedDateIso}
          earliestSelectableDateIso={earliestSelectableDateIso}
          onSelectDate={onPickDate}
        />
      </div>
      {errorMessage ? <ErrorMessage message={errorMessage} /> : null}
    </div>
  )
}
