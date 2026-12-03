import { AnimatePresence, motion } from "motion/react"
import { useLayoutEffect, useRef, useState, type ReactNode } from "react"
import { useCloseOnEscape } from "../hooks/useCloseOnEscape.ts"
import { useCloseOnOutsidePointerDown } from "../hooks/useCloseOnOutsidePointerDown.ts"
import { useFocusScope } from "../hooks/useFocusScope.ts"
import { usePopoverMotionProps } from "../hooks/useOverlayMotion.ts"
import { Button } from "./Button.tsx"
import { HoverTooltip } from "./HoverTooltip.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"

type FilterMenuFrameProps = {
  tooltipLabel: string
  // True when the menu holds a choice that differs from the starting one, so the
  // button is tinted to show that the list is not in its default state.
  isChanged: boolean
  children: ReactNode
}

// The "Filters" button and the panel it opens, shared by the plans page and the
// contacts page so both menus look and behave the same. The frame owns whether
// the panel is open; the page's menu passes the rows that go inside it. The
// panel stays open while rows are clicked, so several choices can be changed at
// once, and closes on a click outside it or on Escape. The panel grows out of
// the button when it opens and fades when it closes. For the keyboard, focus
// moves into the panel when it opens, the arrow keys move between its rows, and
// focus goes back to the Filters button when it closes (`useFocusScope`).
export function FilterMenuFrame({ tooltipLabel, isChanged, children }: FilterMenuFrameProps) {
  const filterRootRef = useRef<HTMLDivElement>(null)
  const filterMenuRef = useRef<HTMLDivElement>(null)
  const popoverMotionProps = usePopoverMotionProps()
  const [isFilterMenuOpen, setIsFilterMenuOpen] = useState(false)
  // False lines the panel's right edge up with the button's right edge, which is
  // where it opens when the button is at the right end of the page header. True
  // lines the left edges up instead, for a button that sits at the left of the
  // page (the header wraps when the session drawer leaves the page little room),
  // where a panel opened to the left would run under the sidebar and be cut off.
  const [opensToTheRight, setOpensToTheRight] = useState(false)

  // Chooses the side before the browser paints, from the room between the
  // button's right edge and the left edge of the scrolling page it is in.
  useLayoutEffect(() => {
    const filterRoot = filterRootRef.current
    const filterMenu = filterMenuRef.current
    if (!isFilterMenuOpen || filterRoot === null || filterMenu === null) {
      return
    }
    const pageLeftEdge = filterRoot.closest(".scroll-area")?.getBoundingClientRect().left ?? 0
    const menuLeftEdgeWhenOpenedToTheLeft = filterRoot.getBoundingClientRect().right - filterMenu.offsetWidth
    setOpensToTheRight(menuLeftEdgeWhenOpenedToTheLeft < pageLeftEdge)
  }, [isFilterMenuOpen])

  useCloseOnOutsidePointerDown({
    isActive: isFilterMenuOpen,
    containerRefs: [filterRootRef],
    onPointerDownOutside: () => setIsFilterMenuOpen(false),
  })
  useCloseOnEscape({ isActive: isFilterMenuOpen, onClose: () => setIsFilterMenuOpen(false) })
  useFocusScope({ containerRef: filterMenuRef, isActive: isFilterMenuOpen, shouldUseMenuKeys: true })

  const filterButtonClassName = isChanged
    ? "border-primary/40 text-primary"
    : "border-surface-container-high text-on-surface-variant hover:border-primary/50 hover:text-on-surface"

  return (
    <div ref={filterRootRef} className="relative">
      <HoverTooltip label={tooltipLabel}>
        <Button
          type="button"
          aria-expanded={isFilterMenuOpen}
          aria-haspopup="menu"
          className={`flex items-center gap-2 rounded-shape-sm border bg-surface-container px-4 py-2 text-label-md transition-all ${filterButtonClassName}`}
          onClick={() => setIsFilterMenuOpen(!isFilterMenuOpen)}
        >
          <MaterialIcon size="sm" name="tune" className="text-outline" />
          <span>Filters</span>
          <MaterialIcon size="sm" name="expand_more" className="text-outline" />
        </Button>
      </HoverTooltip>
      <AnimatePresence>
        {isFilterMenuOpen ? (
          <motion.div
            key="filter-menu"
            {...popoverMotionProps}
            ref={filterMenuRef}
            role="menu"
            aria-label={tooltipLabel}
            className={`absolute layer-menu mt-2 w-64 rounded-shape-md border border-surface-bright bg-surface-container py-1 shadow-floating ${
              opensToTheRight ? "left-0 origin-top-left" : "right-0 origin-top-right"
            }`}
          >
            {children}
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  )
}
