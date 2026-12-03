import { useEffect, useRef, useState, type ReactNode, type RefObject } from "react"
import { FadeList } from "../FadeInOut.tsx"

// How many rows show at first, and how many more each time the person scrolls to
// the end of the shown ones. A photographer with a year of bookings has hundreds
// of plans, and a plan row is about fifty elements, so drawing every row made the
// plans page slow to open. Rows that are off screen are not needed yet.
export const ROWS_PER_REVEAL = 40

// How far below the viewport the end of the list may be before more rows are
// added, so the next rows are ready before the person reaches them.
const REVEAL_MARGIN = "600px"

type ProgressiveRowsProps<Row> = {
  rows: Row[]
  // Draws one row. It must return an element with its own `key`, such as a
  // `FadeListItem`, because the rows sit in a `FadeList`.
  renderRow: (row: Row, rowIndex: number) => ReactNode
  // `li` when the rows sit in a `ul`, where a `div` is not allowed. `div` otherwise.
  endMarkerElement?: "div" | "li"
}

// A list that draws its first `ROWS_PER_REVEAL` rows and adds the same number each
// time its end comes near the screen. The rows already drawn stay, so scrolling
// back up costs nothing and a row the person is editing does not disappear. A
// change of the rows (a filter, a search, a new sort) keeps the number shown, so
// the list does not jump back to the top of a long scroll.
export function ProgressiveRows<Row>({ rows, renderRow, endMarkerElement = "div" }: ProgressiveRowsProps<Row>) {
  const [shownRowCount, setShownRowCount] = useState(ROWS_PER_REVEAL)
  const endMarkerRef = useRef<HTMLElement | null>(null)
  const hasHiddenRows = rows.length > shownRowCount

  // The observer is made again after every reveal. A new observer reports the
  // end marker's current position at once, so when the new rows are still too
  // short to push the end off screen, the next batch is added without a scroll.
  useEffect(() => {
    const endMarker = endMarkerRef.current
    if (!hasHiddenRows || endMarker === null) {
      return
    }
    const endObserver = new IntersectionObserver(
      (observedEntries) => {
        if (observedEntries.some((observedEntry) => observedEntry.isIntersecting)) {
          setShownRowCount((currentCount) => currentCount + ROWS_PER_REVEAL)
        }
      },
      { rootMargin: REVEAL_MARGIN },
    )
    endObserver.observe(endMarker)
    return () => endObserver.disconnect()
  }, [hasHiddenRows, shownRowCount])

  return (
    <>
      <FadeList>{rows.slice(0, shownRowCount).map((row, rowIndex) => renderRow(row, rowIndex))}</FadeList>
      {hasHiddenRows ? <EndMarker element={endMarkerElement} markerRef={endMarkerRef} /> : null}
    </>
  )
}

// The empty element after the shown rows that the observer watches. It spans every
// column of a card grid, so it does not take a card's place.
function EndMarker({ element, markerRef }: { element: "div" | "li"; markerRef: RefObject<HTMLElement | null> }) {
  const markerClassName = "col-span-full"
  if (element === "li") {
    return <li ref={markerRef as RefObject<HTMLLIElement | null>} aria-hidden="true" className={markerClassName} />
  }
  return <div ref={markerRef as RefObject<HTMLDivElement | null>} aria-hidden="true" className={markerClassName} />
}
