import { useEffect, useLayoutEffect, useRef, type RefObject } from "react"
import { FOCUSABLE_CONTROL_SELECTOR, menuFocusTargetIndex, tabWrapTargetIndex } from "./focusScopeRules.ts"

type UseFocusScopeOptions = {
  containerRef: RefObject<HTMLElement | null>
  // True while the pop-up is open. Becoming false, or unmounting, gives focus back.
  isActive: boolean
  // A dialog keeps Tab and Shift+Tab inside itself. A menu or a date picker does not.
  shouldTrapTab?: boolean
  // A menu moves between its items with the arrow keys, Home and End.
  shouldUseMenuKeys?: boolean
  // A selector for the control that should take focus first, such as the selected
  // day of a calendar. Without it, or when nothing matches, an element marked
  // `data-autofocus` takes focus, and then the first focusable control.
  initialFocusSelector?: string
}

// How many animation frames (about a sixth of a second) the first focus is retried
// for when the pop-up is not ready to take focus.
const MAXIMUM_FOCUS_RETRY_FRAMES = 10

function isShownOnPage(element: HTMLElement): boolean {
  return element.getClientRects().length > 0
}

function focusableControlsIn(container: HTMLElement): HTMLElement[] {
  return Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE_CONTROL_SELECTOR)).filter(isShownOnPage)
}

// Looks after keyboard focus for a pop-up. Its parts, in order:
// 1. When the pop-up opens, it remembers the control that had focus, such as the
//    button that opened it. This runs before the browser paints and before any
//    control inside the pop-up focuses itself, so the right control is kept.
// 2. It moves focus into the pop-up, unless a control inside already took it (a
//    dialog that focuses its first field does). A pop-up that is still hidden
//    while it is positioned gets the focus a frame or two later.
// 3. For a dialog it keeps Tab inside; for a menu it moves between items with
//    the arrow keys.
// 4. When the pop-up closes, focus goes back to the remembered control, as long
//    as focus was inside the pop-up or nowhere. A person who clicked on something
//    else keeps their focus. This happens after the update that closes the pop-up
//    has finished, because React puts focus back where it was during an update.
// Without this, a pop-up built by hand opened with focus still on the button
// behind it, and closing it dropped focus to the top of the page, so a person
// using only the keyboard had to find their place again each time.
export function useFocusScope({
  containerRef,
  isActive,
  shouldTrapTab = false,
  shouldUseMenuKeys = false,
  initialFocusSelector,
}: UseFocusScopeOptions): void {
  const openerRef = useRef<HTMLElement | null>(null)
  // The pop-up's element, kept from the moment it opened. The container ref
  // cannot be trusted when focus is given back: React detaches refs for a moment
  // while it runs effects twice in development, and after the pop-up is removed.
  const scopeElementRef = useRef<HTMLElement | null>(null)

  // Runs before the browser paints and before any control inside the pop-up
  // focuses itself, so it sees the control that had focus when the pop-up opened.
  // When StrictMode runs it a second time, focus is already inside the pop-up, so
  // the opener remembered on the first run is kept; otherwise closing would try
  // to give focus back to a control of the closed pop-up itself.
  useLayoutEffect(() => {
    if (!isActive) {
      return
    }
    const container = containerRef.current
    scopeElementRef.current = container
    const focusedElement = document.activeElement
    const isFocusInsidePopUp = container !== null && container.contains(focusedElement)
    if (isFocusInsidePopUp) {
      return
    }
    openerRef.current = focusedElement instanceof HTMLElement && focusedElement !== document.body ? focusedElement : null
  }, [isActive, containerRef])

  // Gives focus back when the pop-up closes. This has to be a normal effect and
  // not a layout effect: while React applies a change to the page it remembers
  // which element had focus and puts focus back on that element when it is done,
  // so focus moved from inside the same update is undone. A normal effect runs
  // after that update has finished.
  //
  // In development, React's StrictMode runs every effect, cleans it up, and runs it
  // again at once, while the pop-up stays open. Giving focus back during that
  // cleanup took focus away from a field inside the pop-up for a moment, and a field
  // that closes when it loses focus (the tag field of the picture details dialog,
  // opened by "New tag" in the picture's right-click menu) closed before the person
  // could type. So the cleanup waits for a microtask (a step that runs right after the
  // current work) and gives focus back only when the effect did not run again, which
  // means the pop-up really closed.
  const openEffectRunCountRef = useRef(0)
  useEffect(() => {
    if (!isActive) {
      return
    }
    openEffectRunCountRef.current += 1
    const thisRunNumber = openEffectRunCountRef.current
    return () => {
      queueMicrotask(() => {
        const isStillOpen = openEffectRunCountRef.current !== thisRunNumber
        if (isStillOpen) {
          return
        }
        const opener = openerRef.current
        openerRef.current = null
        const scopeElement = scopeElementRef.current
        const focusIsInsideOrNowhere =
          document.activeElement === document.body ||
          document.activeElement === null ||
          (scopeElement !== null && scopeElement.contains(document.activeElement))
        if (opener !== null && opener.isConnected && focusIsInsideOrNowhere) {
          opener.focus()
        }
      })
    }
  }, [isActive, containerRef])

  useEffect(() => {
    const container = containerRef.current
    if (!isActive || container === null || container.contains(document.activeElement)) {
      return
    }
    const preferredControl = initialFocusSelector === undefined ? null : container.querySelector<HTMLElement>(initialFocusSelector)
    const markedControl = container.querySelector<HTMLElement>("[data-autofocus]")
    const target = preferredControl ?? markedControl ?? focusableControlsIn(container)[0] ?? container
    if (target === container && !container.hasAttribute("tabindex")) {
      container.setAttribute("tabindex", "-1")
    }
    // A pop-up that is positioned after it first draws (the timeline popover
    // starts hidden until it knows where to sit) cannot take focus yet: the browser
    // ignores `focus()` on a hidden element. So the focus is tried again on the next
    // few frames, until it lands.
    let attemptsLeft = MAXIMUM_FOCUS_RETRY_FRAMES
    let retryFrameId: number | null = null
    function tryToFocusTarget() {
      target.focus()
      if (document.activeElement !== target && attemptsLeft > 0) {
        attemptsLeft -= 1
        retryFrameId = window.requestAnimationFrame(tryToFocusTarget)
      }
    }
    tryToFocusTarget()
    return () => {
      if (retryFrameId !== null) {
        window.cancelAnimationFrame(retryFrameId)
      }
    }
  }, [isActive, containerRef, initialFocusSelector])

  useEffect(() => {
    const container = containerRef.current
    if (!isActive || container === null || (!shouldTrapTab && !shouldUseMenuKeys)) {
      return
    }
    function moveFocusByKey(keyEvent: KeyboardEvent) {
      const controls = focusableControlsIn(container as HTMLElement)
      const activeIndex = controls.findIndex((control) => control === document.activeElement)
      let targetIndex: number | null = null
      if (shouldTrapTab && keyEvent.key === "Tab") {
        targetIndex = tabWrapTargetIndex({ focusableCount: controls.length, activeIndex, isShiftPressed: keyEvent.shiftKey })
        if (controls.length === 0) {
          keyEvent.preventDefault()
        }
      } else if (shouldUseMenuKeys) {
        targetIndex = menuFocusTargetIndex({ focusableCount: controls.length, activeIndex, key: keyEvent.key })
      }
      if (targetIndex !== null) {
        keyEvent.preventDefault()
        controls[targetIndex]?.focus()
      }
    }
    container.addEventListener("keydown", moveFocusByKey)
    return () => {
      container.removeEventListener("keydown", moveFocusByKey)
    }
  }, [isActive, containerRef, shouldTrapTab, shouldUseMenuKeys])
}
