// The rules for moving keyboard focus inside a pop-up. They work on positions in
// the list of focusable controls, and touch no page, so a test can check them.

// Which controls count as focusable: links, buttons, fields, and anything given a
// tab stop, except the ones that are disabled or taken out of the tab order.
export const FOCUSABLE_CONTROL_SELECTOR = [
  "a[href]",
  "button:not([disabled])",
  "input:not([disabled]):not([type='hidden'])",
  "select:not([disabled])",
  "textarea:not([disabled])",
  "[contenteditable='true']",
  "[tabindex]:not([tabindex='-1'])",
].join(",")

// Where Tab should send focus from `activeIndex` in a list of `focusableCount`
// controls, when a dialog keeps focus inside itself. It returns null when the
// browser's own Tab step stays inside the dialog and nothing needs to be done,
// and the position to jump to when Tab would leave the dialog: forward from the
// last control wraps to the first, backward from the first wraps to the last. An
// `activeIndex` of -1 means focus is on the dialog itself or outside it, so
// Tab goes to the first control and Shift+Tab to the last.
export function tabWrapTargetIndex({
  focusableCount,
  activeIndex,
  isShiftPressed,
}: {
  focusableCount: number
  activeIndex: number
  isShiftPressed: boolean
}): number | null {
  if (focusableCount === 0) {
    return null
  }
  const lastIndex = focusableCount - 1
  if (isShiftPressed) {
    return activeIndex <= 0 ? lastIndex : null
  }
  if (activeIndex === -1 || activeIndex === lastIndex) {
    return 0
  }
  return null
}

// Where an arrow key, Home or End sends focus inside a menu: the next or
// previous item, wrapping at both ends, or the first or last item. It returns
// null for any other key, so the key keeps its normal job. `activeIndex` -1
// (focus on the menu itself) makes ArrowDown go to the first item and ArrowUp
// to the last.
export function menuFocusTargetIndex({
  focusableCount,
  activeIndex,
  key,
}: {
  focusableCount: number
  activeIndex: number
  key: string
}): number | null {
  if (focusableCount === 0) {
    return null
  }
  const lastIndex = focusableCount - 1
  if (key === "Home") {
    return 0
  }
  if (key === "End") {
    return lastIndex
  }
  if (key === "ArrowDown") {
    return activeIndex >= lastIndex ? 0 : activeIndex + 1
  }
  if (key === "ArrowUp") {
    return activeIndex <= 0 ? lastIndex : activeIndex - 1
  }
  return null
}
