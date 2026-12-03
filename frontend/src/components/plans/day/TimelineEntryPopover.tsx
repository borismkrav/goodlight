import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react"
import { createPortal } from "react-dom"
import { useCloseOnOutsidePointerDown } from "../../../hooks/useCloseOnOutsidePointerDown.ts"
import { useFocusScope } from "../../../hooks/useFocusScope.ts"

// The space between the block and the popover, and the space the popover keeps
// from the edges of the window.
const POPOVER_GAP_PX = 8
const VIEWPORT_MARGIN_PX = 8

type PopoverPosition = {
  topPx: number
  leftPx: number
  // False while the block is scrolled out of the chart's visible area or is not
  // drawn, so the popover does not float over the page with nothing to point at.
  isAnchorVisible: boolean
}

type TimelineEntryPopoverProps = {
  // The block the popover opens from. The chart marks each block with
  // `data-entry-id`, which is how the popover finds it on the page.
  anchorEntryId: string
  // Accessible name of the popover, such as "Edit Sunrise Backlit".
  ariaLabel: string
  onClose: () => void
  children: ReactNode
}

function clampIntoRange(value: number, lowest: number, highest: number): number {
  return Math.min(Math.max(value, lowest), Math.max(lowest, highest))
}

// Works out where the popover goes from the measured block and popover. It lines
// up with the block's left edge and sits under it, or above it when there is not
// enough room under it, and it never leaves the window.
function popoverPositionFor(anchorElement: HTMLElement, popoverElement: HTMLElement): PopoverPosition {
  const anchorBounds = anchorElement.getBoundingClientRect()
  const popoverWidthPx = popoverElement.offsetWidth
  const popoverHeightPx = popoverElement.offsetHeight

  const topPxWhenBelow = anchorBounds.bottom + POPOVER_GAP_PX
  const topPxWhenAbove = anchorBounds.top - POPOVER_GAP_PX - popoverHeightPx
  const fitsBelow = topPxWhenBelow + popoverHeightPx <= window.innerHeight - VIEWPORT_MARGIN_PX
  const fitsAbove = topPxWhenAbove >= VIEWPORT_MARGIN_PX
  const preferredTopPx = fitsBelow || !fitsAbove ? topPxWhenBelow : topPxWhenAbove

  const scrollingChartElement = anchorElement.closest(".scroll-area")
  const chartBounds = scrollingChartElement === null ? null : scrollingChartElement.getBoundingClientRect()
  const isAnchorVisible =
    chartBounds === null ||
    (anchorBounds.right > chartBounds.left &&
      anchorBounds.left < chartBounds.right &&
      anchorBounds.bottom > chartBounds.top &&
      anchorBounds.top < chartBounds.bottom)

  return {
    topPx: clampIntoRange(
      preferredTopPx,
      VIEWPORT_MARGIN_PX,
      window.innerHeight - VIEWPORT_MARGIN_PX - popoverHeightPx,
    ),
    leftPx: clampIntoRange(
      anchorBounds.left,
      VIEWPORT_MARGIN_PX,
      window.innerWidth - VIEWPORT_MARGIN_PX - popoverWidthPx,
    ),
    isAnchorVisible,
  }
}

// The floating panel that opens next to a block on the Timeline chart when the
// person clicks the block. It holds the block's controls (times, lock),
// passed in as `children`. It is drawn in `document.body` at a fixed spot under
// the block, because the chart sits in a scroll area that would clip a panel
// drawn inside it. It follows the block while the chart or the page scrolls, the
// window resizes, the block is dragged, or the panel's own height changes (an
// error line appears under the times). Escape, or a press outside both the
// popover and its block, closes it. A press on the block itself does not
// close it, so a click on the selected block, or the start of a drag on it, does
// not close the popover and reopen it. A press on another block closes this one,
// and that block's click opens its own popover.
export function TimelineEntryPopover({ anchorEntryId, ariaLabel, onClose, children }: TimelineEntryPopoverProps) {
  const popoverRef = useRef<HTMLDivElement>(null)
  const anchorRef = useRef<HTMLElement | null>(null)
  const [position, setPosition] = useState<PopoverPosition | null>(null)

  function findAnchorElement(): HTMLElement | null {
    return document.querySelector<HTMLElement>(`[data-entry-id="${anchorEntryId}"]`)
  }

  function moveToAnchor() {
    const anchorElement = findAnchorElement()
    anchorRef.current = anchorElement
    const popoverElement = popoverRef.current
    if (anchorElement === null || popoverElement === null) {
      setPosition(null)
      return
    }
    const nextPosition = popoverPositionFor(anchorElement, popoverElement)
    setPosition((currentPosition) =>
      currentPosition !== null &&
      currentPosition.topPx === nextPosition.topPx &&
      currentPosition.leftPx === nextPosition.leftPx &&
      currentPosition.isAnchorVisible === nextPosition.isAnchorVisible
        ? currentPosition
        : nextPosition,
    )
  }

  // Runs after every render of the Timeline tab, before the browser paints, so a
  // block that moved (a drag, a ripple, a saved time) takes the popover with it
  // in the same frame. Nothing changes state when the position is the same.
  useLayoutEffect(moveToAnchor)

  useEffect(() => {
    const popoverElement = popoverRef.current
    if (popoverElement === null) {
      return
    }
    const resizeObserver = new ResizeObserver(moveToAnchor)
    resizeObserver.observe(popoverElement)
    window.addEventListener("scroll", moveToAnchor, true)
    window.addEventListener("resize", moveToAnchor)
    return () => {
      resizeObserver.disconnect()
      window.removeEventListener("scroll", moveToAnchor, true)
      window.removeEventListener("resize", moveToAnchor)
    }
    // `moveToAnchor` reads the latest block id from the render it closes over.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [anchorEntryId])

  useCloseOnOutsidePointerDown({
    isActive: true,
    containerRefs: [popoverRef, anchorRef],
    onPointerDownOutside: onClose,
  })

  // The popover is drawn at the end of the page, so Tab would reach it last, and
  // after Escape focus would drop to the top of the page. The scope moves focus
  // into it when it opens, keeps Tab inside, and gives focus back to the block
  // that opened it.
  useFocusScope({ containerRef: popoverRef, isActive: true, shouldTrapTab: true })

  const positionStyle =
    position === null || !position.isAnchorVisible
      ? { top: 0, left: 0, visibility: "hidden" as const }
      : { top: position.topPx, left: position.leftPx }

  return createPortal(
    <div
      ref={popoverRef}
      role="dialog"
      aria-modal="true"
      aria-label={ariaLabel}
      style={positionStyle}
      className="fixed layer-menu w-80 max-w-[calc(100vw-1rem)] rounded-shape-md border border-surface-container-high/60 bg-surface-container-low p-4 shadow-floating backdrop-blur-xl"
      onKeyDown={(keyEvent) => {
        // A menu inside the dialog marks its own Escape as handled, so that press
        // closes only the menu.
        if (keyEvent.key === "Escape" && !keyEvent.defaultPrevented) {
          keyEvent.preventDefault()
          onClose()
        }
      }}
    >
      {children}
    </div>,
    document.body,
  )
}
