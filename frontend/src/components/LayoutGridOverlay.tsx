import { useEffect, useState } from "react"
import { createPortal } from "react-dom"

// The number of columns drawn: the most any page width class uses.
const MAXIMUM_COLUMN_COUNT = 12

// The columns that exist at every page width, then the ones added from 600px
// of page width, then the ones added from 840px. Each group is hidden until
// its page width class is reached, so the number of visible cells is the
// number of columns the real `layout-grid` has.
const ALWAYS_VISIBLE_COLUMN_COUNT = 4
const MEDIUM_PAGE_COLUMN_COUNT = 8

// Finds the first page container that is on screen: the element the stylesheet
// reads `page-*` and `layout-grid` widths from. The class name `@container/page`
// has characters a class selector cannot hold, so this matches the class text.
function findVisiblePageContainer(): HTMLElement | null {
  const pageContainers = document.querySelectorAll<HTMLElement>('[class*="@container/page"]')
  for (const pageContainer of pageContainers) {
    const isOnScreen = pageContainer.offsetWidth > 0 && pageContainer.offsetHeight > 0
    if (isOnScreen) {
      return pageContainer
    }
  }
  return null
}

// The columns and the width class, drawn inside the page container. They are
// children of the container, so the stylesheet picks their column count with
// the same `layout-grid` and `page-*` rules a real page uses. That is why the
// picture can be trusted: it is not a second copy of the breakpoints.
function GridColumns({ containerRectangle }: { containerRectangle: DOMRect }) {
  const columnNumbers = Array.from({ length: MAXIMUM_COLUMN_COUNT }, (_unused, columnIndex) => columnIndex)

  function columnVisibilityClassName(columnIndex: number): string {
    if (columnIndex < ALWAYS_VISIBLE_COLUMN_COUNT) {
      return "block"
    }
    if (columnIndex < MEDIUM_PAGE_COLUMN_COUNT) {
      return "hidden page-medium:block"
    }
    return "hidden page-expanded:block"
  }

  return (
    <div
      aria-hidden="true"
      className="layer-tooltip pointer-events-none fixed"
      style={{
        top: containerRectangle.top,
        left: containerRectangle.left,
        width: containerRectangle.width,
        height: containerRectangle.height,
      }}
    >
      <div className="layout-grid h-full">
        {columnNumbers.map((columnIndex) => (
          <div
            key={columnIndex}
            className={`${columnVisibilityClassName(columnIndex)} h-full bg-primary-container/10 ring-1 ring-primary-container/25`}
          />
        ))}
      </div>
      <p className="absolute top-0 right-0 rounded-bl-shape-sm bg-surface-container-high px-3 py-1 font-mono text-label-md text-on-surface">
        <span className="page-medium:hidden">compact · 4 columns</span>
        <span className="hidden page-medium:inline page-expanded:hidden">medium · 8 columns</span>
        <span className="hidden page-expanded:inline page-large:hidden">expanded · 12 columns</span>
        <span className="hidden page-large:inline page-xlarge:hidden">large · 12 columns</span>
        <span className="hidden page-xlarge:inline">xlarge · 12 columns</span>
        {` · ${Math.round(containerRectangle.width)}px`}
      </p>
    </div>
  )
}

// A developer tool that draws the 4, 8 or 12 layout columns over the page, to
// check that a section lines up with the grid. Press Ctrl+Shift+G to show or
// hide it. `App` mounts it only when `import.meta.env.DEV` is true, so a
// production build never contains the shortcut and a visitor never sees it.
//
// It draws over the first page container on screen and redraws when the window
// or the container changes size, such as when the session drawer opens.
export function LayoutGridOverlay() {
  const [isShown, setIsShown] = useState(false)
  const [pageContainer, setPageContainer] = useState<HTMLElement | null>(null)
  const [containerRectangle, setContainerRectangle] = useState<DOMRect | null>(null)

  useEffect(() => {
    function toggleOnShortcut(keyboardEvent: KeyboardEvent) {
      const isShortcut = keyboardEvent.ctrlKey && keyboardEvent.shiftKey && keyboardEvent.code === "KeyG"
      if (isShortcut) {
        setIsShown((wasShown) => !wasShown)
      }
    }
    window.addEventListener("keydown", toggleOnShortcut)
    return () => window.removeEventListener("keydown", toggleOnShortcut)
  }, [])

  useEffect(() => {
    if (!isShown) {
      return
    }

    function measurePageContainer() {
      const foundContainer = findVisiblePageContainer()
      setPageContainer(foundContainer)
      setContainerRectangle(foundContainer ? foundContainer.getBoundingClientRect() : null)
    }

    measurePageContainer()
    const resizeObserver = new ResizeObserver(measurePageContainer)
    resizeObserver.observe(document.body)
    window.addEventListener("scroll", measurePageContainer, true)
    return () => {
      resizeObserver.disconnect()
      window.removeEventListener("scroll", measurePageContainer, true)
    }
  }, [isShown])

  const canDrawColumns = isShown && pageContainer !== null && containerRectangle !== null
  if (!canDrawColumns) {
    return null
  }
  return createPortal(<GridColumns containerRectangle={containerRectangle} />, pageContainer)
}
