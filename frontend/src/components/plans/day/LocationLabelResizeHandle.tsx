import type { KeyboardEvent as ReactKeyboardEvent, PointerEvent as ReactPointerEvent } from "react"
import {
  clampLocationLabelWidthRems,
  MAXIMUM_LOCATION_LABEL_WIDTH_REMS,
  MINIMUM_LOCATION_LABEL_WIDTH_REMS,
} from "./scheduleChartSizes.ts"

// How far an arrow key moves the edge, in rem.
const KEYBOARD_STEP_REMS = 1

type LocationLabelResizeHandleProps = {
  locationLabelWidthRems: number
  onLocationLabelWidthChange: (widthRems: number) => void
  // Every row of the name column draws a handle on its right edge, so the whole
  // edge can be grabbed. Only one of them is a tab stop, so a keyboard user does
  // not tab through one per row.
  isKeyboardReachable: boolean
}

// The grab strip on the right edge of the location-name column. Dragging it sideways
// sets the column's width: the width at the start of the drag plus how far the
// pointer has moved, converted from pixels to rem. The arrow keys do the same in
// steps, for a person who cannot drag.
export function LocationLabelResizeHandle({
  locationLabelWidthRems,
  onLocationLabelWidthChange,
  isKeyboardReachable,
}: LocationLabelResizeHandleProps) {
  function startResize(pointerEvent: ReactPointerEvent<HTMLDivElement>) {
    pointerEvent.preventDefault()
    const handle = pointerEvent.currentTarget
    handle.setPointerCapture(pointerEvent.pointerId)
    const remInPixels = Number.parseFloat(getComputedStyle(document.documentElement).fontSize)
    const startPointerX = pointerEvent.clientX
    const startWidthRems = locationLabelWidthRems

    function resizeToPointer(moveEvent: PointerEvent) {
      const movedRems = (moveEvent.clientX - startPointerX) / remInPixels
      onLocationLabelWidthChange(clampLocationLabelWidthRems(startWidthRems + movedRems))
    }
    function stopResize() {
      handle.removeEventListener("pointermove", resizeToPointer)
      handle.removeEventListener("pointerup", stopResize)
      handle.removeEventListener("pointercancel", stopResize)
    }
    handle.addEventListener("pointermove", resizeToPointer)
    handle.addEventListener("pointerup", stopResize)
    handle.addEventListener("pointercancel", stopResize)
  }

  function resizeWithKeyboard(keyEvent: ReactKeyboardEvent<HTMLDivElement>) {
    if (keyEvent.key !== "ArrowLeft" && keyEvent.key !== "ArrowRight") {
      return
    }
    keyEvent.preventDefault()
    const stepRems = keyEvent.key === "ArrowRight" ? KEYBOARD_STEP_REMS : -KEYBOARD_STEP_REMS
    onLocationLabelWidthChange(clampLocationLabelWidthRems(locationLabelWidthRems + stepRems))
  }

  return (
    <div
      role={isKeyboardReachable ? "separator" : undefined}
      aria-hidden={isKeyboardReachable ? undefined : true}
      aria-orientation={isKeyboardReachable ? "vertical" : undefined}
      aria-label={isKeyboardReachable ? "Location name column width" : undefined}
      aria-valuenow={isKeyboardReachable ? Math.round(locationLabelWidthRems) : undefined}
      aria-valuemin={isKeyboardReachable ? MINIMUM_LOCATION_LABEL_WIDTH_REMS : undefined}
      aria-valuemax={isKeyboardReachable ? MAXIMUM_LOCATION_LABEL_WIDTH_REMS : undefined}
      tabIndex={isKeyboardReachable ? 0 : undefined}
      className="absolute inset-y-0 right-0 w-1 cursor-col-resize touch-none transition-colors duration-short hover:bg-primary/40 active:bg-primary/60"
      onPointerDown={startResize}
      onKeyDown={isKeyboardReachable ? resizeWithKeyboard : undefined}
    />
  )
}
