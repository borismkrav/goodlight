import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react"
import { createPortal } from "react-dom"

// Where the bubble sits next to the element it describes. "auto" puts it above
// the element, or below when there is no room above. "left" puts it beside the
// element, for buttons on the right edge of the screen. "right" puts it beside the
// element on the right, for text stacked in a column at the left edge of the
// screen, where a bubble above the text would cover the line before it.
export type TooltipPlacement = "auto" | "left" | "right"

type TooltipPosition = {
  topPx: number
  leftPx: number
}

// The space between the element and the bubble, and the space the bubble keeps
// from the edges of the window.
const tooltipGapPx = 8
const viewportMarginPx = 8

// The hide function of the tooltip opened last. Opening a tooltip calls it
// first, so two bubbles never stack. It is not cleared on hide, because hiding
// a tooltip that is already hidden does nothing. Pointer events reach the outer element
// before the inner one, so the innermost tooltip is the one that stays open: a
// cut-off name inside a row with its own tooltip shows the name.
let hideOpenTooltip: (() => void) | null = null

function clampIntoRange(value: number, lowest: number, highest: number): number {
  return Math.min(Math.max(value, lowest), Math.max(lowest, highest))
}

// Places the bubble from the measured sizes of the element and the bubble, and
// keeps it inside the window. A long label, such as the full text of a cut-off
// paragraph, makes a wide and tall bubble, so a fixed offset is not enough:
// under a name in the left sidebar the bubble would start off screen.
function tooltipPositionFor(host: HTMLElement, tooltipElement: HTMLElement, placement: TooltipPlacement): TooltipPosition {
  const hostBounds = host.getBoundingClientRect()
  const tooltipWidthPx = tooltipElement.offsetWidth
  const tooltipHeightPx = tooltipElement.offsetHeight
  const lowestTopPx = viewportMarginPx
  const highestTopPx = window.innerHeight - viewportMarginPx - tooltipHeightPx
  const lowestLeftPx = viewportMarginPx
  const highestLeftPx = window.innerWidth - viewportMarginPx - tooltipWidthPx

  if (placement === "left") {
    const centeredTopPx = hostBounds.top + hostBounds.height / 2 - tooltipHeightPx / 2
    return {
      topPx: clampIntoRange(centeredTopPx, lowestTopPx, highestTopPx),
      leftPx: clampIntoRange(hostBounds.left - tooltipGapPx - tooltipWidthPx, lowestLeftPx, highestLeftPx),
    }
  }

  if (placement === "right") {
    const centeredTopPx = hostBounds.top + hostBounds.height / 2 - tooltipHeightPx / 2
    return {
      topPx: clampIntoRange(centeredTopPx, lowestTopPx, highestTopPx),
      leftPx: clampIntoRange(hostBounds.right + tooltipGapPx, lowestLeftPx, highestLeftPx),
    }
  }

  const topPxWhenAbove = hostBounds.top - tooltipGapPx - tooltipHeightPx
  const fitsAbove = topPxWhenAbove >= viewportMarginPx
  const topPx = fitsAbove ? topPxWhenAbove : hostBounds.bottom + tooltipGapPx
  const centeredLeftPx = hostBounds.left + hostBounds.width / 2 - tooltipWidthPx / 2
  return {
    topPx: clampIntoRange(topPx, lowestTopPx, highestTopPx),
    leftPx: clampIntoRange(centeredLeftPx, lowestLeftPx, highestLeftPx),
  }
}

// The hover bubble shared by `HoverTooltip` (a label on a button) and
// `TruncatedText` (the full text of cut-off text). The caller calls
// `showTooltipFor` with the element under the pointer and renders
// `tooltipBubble`. The bubble is drawn in `document.body`, so a scroll area or
// a card with `overflow-hidden` does not clip it. It is first drawn hidden,
// measured, and then placed, all before the browser paints, so it never shows
// in the wrong spot. It follows its element while the page scrolls or the
// window resizes. The bubble shows `label`, or `content` when the caller passes
// it, such as the picture and times of a shot on the Shoot Day chart. `label`
// is still required, because the bubble is measured again whenever it changes.
export function useHoverTooltip({
  label,
  content,
  placement = "auto",
}: {
  label: string
  content?: ReactNode
  placement?: TooltipPlacement
}) {
  const tooltipId = useId()
  const tooltipRef = useRef<HTMLSpanElement>(null)
  const [hostElement, setHostElement] = useState<HTMLElement | null>(null)
  const [position, setPosition] = useState<TooltipPosition | null>(null)
  const isTooltipVisible = hostElement !== null

  const hideTooltip = useCallback(() => {
    setHostElement(null)
    setPosition(null)
  }, [])

  function showTooltipFor(host: HTMLElement) {
    if (hideOpenTooltip !== null && hideOpenTooltip !== hideTooltip) {
      hideOpenTooltip()
    }
    hideOpenTooltip = hideTooltip
    setHostElement(host)
  }

  useLayoutEffect(() => {
    const tooltipElement = tooltipRef.current
    if (hostElement === null || tooltipElement === null) {
      return
    }
    setPosition(tooltipPositionFor(hostElement, tooltipElement, placement))
  }, [hostElement, label, placement])

  useEffect(() => {
    if (hostElement === null) {
      return
    }
    const visibleHostElement = hostElement
    function moveTooltip() {
      const tooltipElement = tooltipRef.current
      if (tooltipElement === null) {
        return
      }
      setPosition(tooltipPositionFor(visibleHostElement, tooltipElement, placement))
    }
    window.addEventListener("scroll", moveTooltip, true)
    window.addEventListener("resize", moveTooltip)
    return () => {
      window.removeEventListener("scroll", moveTooltip, true)
      window.removeEventListener("resize", moveTooltip)
    }
  }, [hostElement, placement])

  const positionStyle =
    position === null
      ? { top: 0, left: 0, visibility: "hidden" as const }
      : { top: position.topPx, left: position.leftPx }

  const tooltipBubble: ReactNode = isTooltipVisible
    ? createPortal(
        <span
          ref={tooltipRef}
          id={tooltipId}
          role="tooltip"
          style={positionStyle}
          className="pointer-events-none fixed layer-tooltip w-max max-w-sm rounded-shape-sm border border-surface-container-highest bg-surface-container-high px-3 py-2 text-label-md break-words whitespace-pre-line text-on-surface shadow-floating"
        >
          {content ?? label}
        </span>,
        document.body,
      )
    : null

  return { tooltipId, isTooltipVisible, showTooltipFor, hideTooltip, tooltipBubble }
}
