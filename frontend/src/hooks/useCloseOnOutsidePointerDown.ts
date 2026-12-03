import { useEffect, useEffectEvent, type RefObject } from "react"

type UseCloseOnOutsidePointerDownOptions = {
  isActive: boolean
  containerRefs: RefObject<HTMLElement | null>[]
  onPointerDownOutside: () => void
}

// Calls `onPointerDownOutside` when the person presses the mouse, a finger, or a
// pen anywhere outside every element in `containerRefs`. A menu or a dropdown
// uses it to close itself, so the menus on the plans page, the sidebar, the shot
// cards and the dropdown lists all treat "press elsewhere" the same way. More
// than one container is for a menu drawn in a portal: the button is in one place
// in the page and the menu in another, and a press on either is "inside".
//
// It listens only while `isActive` is true, which is while the menu is open, so a
// closed menu adds no listener to the page. The listener is on `document` and
// reacts to `pointerdown`, the start of the press, so the menu closes as soon as
// the press begins. `containerRefs` and `onPointerDownOutside` are read when the
// press happens, so the caller can pass an inline array and function without the
// listener being removed and added again on every render.
export function useCloseOnOutsidePointerDown({
  isActive,
  containerRefs,
  onPointerDownOutside,
}: UseCloseOnOutsidePointerDownOptions) {
  const isPointerInsideAnyContainer = useEffectEvent((pointerTarget: Node) =>
    containerRefs.some((containerRef) => containerRef.current?.contains(pointerTarget) ?? false),
  )
  const closeFromOutsidePointerDown = useEffectEvent(onPointerDownOutside)

  useEffect(() => {
    if (!isActive) {
      return
    }
    function closeOnPointerDownOutsideContainers(pointerEvent: PointerEvent) {
      const pointerTarget = pointerEvent.target
      if (!(pointerTarget instanceof Node)) {
        return
      }
      if (!isPointerInsideAnyContainer(pointerTarget)) {
        closeFromOutsidePointerDown()
      }
    }
    document.addEventListener("pointerdown", closeOnPointerDownOutsideContainers)
    return () => {
      document.removeEventListener("pointerdown", closeOnPointerDownOutsideContainers)
    }
  }, [isActive])
}
