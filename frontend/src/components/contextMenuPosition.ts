import type { MouseEvent } from "react"

// Where a right-click menu opens, in pixels from the top-left of the window.
export type ContextMenuPosition = {
  leftPx: number
  topPx: number
}

// The position of the pointer of a right-click, where its menu opens. It also
// stops the browser's own menu from opening over it.
export function contextMenuPositionAtPointer(contextMenuEvent: MouseEvent): ContextMenuPosition {
  contextMenuEvent.preventDefault()
  return { leftPx: contextMenuEvent.clientX, topPx: contextMenuEvent.clientY }
}
