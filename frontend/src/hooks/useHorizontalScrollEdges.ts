import { useCallback, useEffect, useRef, useState } from "react"

// How far, in pixels, the content may be from an edge before that edge counts as
// reached. Browsers round scroll positions, so a row scrolled all the way to its
// end can report a fraction of a pixel left.
const EDGE_TOLERANCE_PIXELS = 1

// The class that fades the edges of a sideways-scrolling row, for the edges that
// still have hidden content. The rules are in `index.css`.
export type ScrollFadeClassName = "" | "scroll-fade-start" | "scroll-fade-end" | "scroll-fade-both"

// Tells a sideways-scrolling row which of its edges hide content. A row of tabs
// that is wider than its box scrolls, but nothing on screen says so: the tabs
// at the end are simply cut off. The row's own box is watched for scrolling and
// for a change of its size (the session drawer opening or closing narrows the page),
// and the content is watched for a change of its size too (a tab's count
// appearing). Attach `scrollRef` to the element with `overflow-x: auto`, and put
// `fadeClassName` on that element or on a wrapper around it.
export function useHorizontalScrollEdges() {
  const scrollRef = useRef<HTMLDivElement | null>(null)
  const [hasHiddenStart, setHasHiddenStart] = useState(false)
  const [hasHiddenEnd, setHasHiddenEnd] = useState(false)

  const measureEdges = useCallback(() => {
    const scrollBox = scrollRef.current
    if (scrollBox === null) {
      return
    }
    const hiddenAtEndPixels = scrollBox.scrollWidth - scrollBox.clientWidth - scrollBox.scrollLeft
    setHasHiddenStart(scrollBox.scrollLeft > EDGE_TOLERANCE_PIXELS)
    setHasHiddenEnd(hiddenAtEndPixels > EDGE_TOLERANCE_PIXELS)
  }, [])

  useEffect(() => {
    const scrollBox = scrollRef.current
    if (scrollBox === null) {
      return
    }
    measureEdges()
    scrollBox.addEventListener("scroll", measureEdges, { passive: true })
    const sizeObserver = new ResizeObserver(measureEdges)
    sizeObserver.observe(scrollBox)
    for (const child of Array.from(scrollBox.children)) {
      sizeObserver.observe(child)
    }
    return () => {
      scrollBox.removeEventListener("scroll", measureEdges)
      sizeObserver.disconnect()
    }
  }, [measureEdges])

  let fadeClassName: ScrollFadeClassName = ""
  if (hasHiddenStart && hasHiddenEnd) {
    fadeClassName = "scroll-fade-both"
  } else if (hasHiddenStart) {
    fadeClassName = "scroll-fade-start"
  } else if (hasHiddenEnd) {
    fadeClassName = "scroll-fade-end"
  }
  return { scrollRef, fadeClassName }
}
