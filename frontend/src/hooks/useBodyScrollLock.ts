import { useEffect } from "react"

// How many dialogs are open right now, and what `overflow` the page body had
// before the first of them locked it.
let lockCount = 0
let overflowBeforeFirstLock = ""

// Stops the page behind a dialog from scrolling for as long as the dialog that
// calls this is mounted. The body's `overflow` is set to "hidden" by the first
// dialog and put back by the last one that closes.
//
// A count is needed because two dialogs can be mounted at once: a dialog that
// is fading out stays mounted until its exit animation ends, and the dialog that
// replaced it is already mounted. If each dialog saved and restored `overflow`
// by itself, the second would save "hidden" as the value to restore, and the page
// would stay locked after both closed.
export function useBodyScrollLock() {
  useEffect(() => {
    if (lockCount === 0) {
      overflowBeforeFirstLock = document.body.style.overflow
      document.body.style.overflow = "hidden"
    }
    lockCount += 1
    return () => {
      lockCount -= 1
      if (lockCount === 0) {
        document.body.style.overflow = overflowBeforeFirstLock
      }
    }
  }, [])
}
