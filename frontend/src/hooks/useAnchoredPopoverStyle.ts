import { useEffect, useLayoutEffect, useState, type CSSProperties, type RefObject } from "react"

// The space between the anchor and the popover, and the space the popover keeps
// from the edges of the window.
const POPOVER_GAP_PX = 8
const VIEWPORT_MARGIN_PX = 8

type PopoverPlacement = {
  leftPx: number
  maxHeightPx: number
  // A popover under the anchor is positioned by its top edge. One above the anchor
  // is positioned by its bottom edge, so it stays attached to the anchor while
  // its content loads and its height changes.
  edgeStyle: { top: number } | { bottom: number }
}

type UseAnchoredPopoverStyleOptions = {
  anchorRef: RefObject<HTMLElement | null>
  widthPx: number
  // The height the popover would like. It opens under the anchor when this much
  // fits there, and otherwise on the side with more room.
  preferredHeightPx: number
}

// A scroll event fires for every scroller on the page, including the popover's own
// content, and most of them leave the popover where it is. Keeping the old object
// for those skips a re-render.
function isSamePlacement(first: PopoverPlacement, second: PopoverPlacement): boolean {
  return (
    first.leftPx === second.leftPx &&
    first.maxHeightPx === second.maxHeightPx &&
    JSON.stringify(first.edgeStyle) === JSON.stringify(second.edgeStyle)
  )
}

function placePopoverNextTo(anchorElement: HTMLElement, widthPx: number, preferredHeightPx: number): PopoverPlacement {
  const anchorBounds = anchorElement.getBoundingClientRect()
  const roomBelowPx = window.innerHeight - anchorBounds.bottom - POPOVER_GAP_PX - VIEWPORT_MARGIN_PX
  const roomAbovePx = anchorBounds.top - POPOVER_GAP_PX - VIEWPORT_MARGIN_PX
  const opensBelow = roomBelowPx >= preferredHeightPx || roomBelowPx >= roomAbovePx
  const fittedWidthPx = Math.min(widthPx, window.innerWidth - 2 * VIEWPORT_MARGIN_PX)
  const highestLeftPx = window.innerWidth - VIEWPORT_MARGIN_PX - fittedWidthPx
  return {
    leftPx: Math.min(Math.max(anchorBounds.left, VIEWPORT_MARGIN_PX), highestLeftPx),
    maxHeightPx: Math.min(preferredHeightPx, opensBelow ? roomBelowPx : roomAbovePx),
    edgeStyle: opensBelow
      ? { top: anchorBounds.bottom + POPOVER_GAP_PX }
      : { bottom: window.innerHeight - anchorBounds.top + POPOVER_GAP_PX },
  }
}

// Returns the inline style that puts a `fixed` popover next to `anchorRef`, so
// the whole popover is inside the window. It opens under the anchor when
// `preferredHeightPx` fits there, otherwise on the side with more room, and its
// `maxHeight` is limited to that room, so a tall popover scrolls inside itself
// instead of running off the screen. The style updates when the page scrolls or
// the window resizes. The popover must be drawn in `document.body` (a portal), so
// no parent with a transform changes what `fixed` means. Until the first
// measurement, which happens before the first paint, the style hides the popover.
export function useAnchoredPopoverStyle({
  anchorRef,
  widthPx,
  preferredHeightPx,
}: UseAnchoredPopoverStyleOptions): CSSProperties {
  const [placement, setPlacement] = useState<PopoverPlacement | null>(null)

  function moveNextToAnchor() {
    if (anchorRef.current !== null) {
      const newPlacement = placePopoverNextTo(anchorRef.current, widthPx, preferredHeightPx)
      setPlacement((previousPlacement) =>
        previousPlacement !== null && isSamePlacement(previousPlacement, newPlacement) ? previousPlacement : newPlacement,
      )
    }
  }

  // Measured once on open; later changes come from the listeners below.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useLayoutEffect(moveNextToAnchor, [])
  useEffect(() => {
    window.addEventListener("scroll", moveNextToAnchor, true)
    window.addEventListener("resize", moveNextToAnchor)
    return () => {
      window.removeEventListener("scroll", moveNextToAnchor, true)
      window.removeEventListener("resize", moveNextToAnchor)
    }
    // `moveNextToAnchor` only reads values that never change while the popover is open.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  if (placement === null) {
    return { top: 0, left: 0, visibility: "hidden" }
  }
  return { ...placement.edgeStyle, left: placement.leftPx, maxHeight: placement.maxHeightPx }
}
