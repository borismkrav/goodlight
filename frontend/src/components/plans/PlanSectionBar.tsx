import { useEffect } from "react"
import { NavLink, useLocation } from "react-router-dom"
import type { Plan } from "../../api/types.ts"
import { useHorizontalScrollEdges } from "../../hooks/useHorizontalScrollEdges.ts"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { ScrollArea } from "../ScrollArea.tsx"
import { PlanSectionCount } from "./planSectionCounts.tsx"
import { planSectionPathFor, planSections } from "./planSections.ts"

const activeTabClassName = "border-primary-container text-primary"
const inactiveTabClassName = "border-transparent text-on-surface-variant hover:text-on-surface"
const tabLayoutClassName =
  "flex h-full shrink-0 items-center gap-2 border-b-2 px-3 text-label-lg font-medium whitespace-nowrap transition-colors"

// How far from the bar's edge a tab is placed when the bar scrolls to it. The
// bar fades 2rem at an edge that hides tabs (`scroll-fade-*` in `index.css`), so
// a tab placed any closer would sit under the fade and look cut off.
const SCROLLED_TAB_EDGE_MARGIN_PIXELS = 32

type PlanSectionBarProps = {
  plan: Plan
}

// Scrolls the bar sideways so the tab of the page on screen is fully visible,
// and does nothing when it already is. React Router marks that tab's link with
// `aria-current="page"`. `scrollIntoView` is not used because it also scrolls the
// page, and this bar sticks to the top of the page.
function scrollActiveTabIntoView(scrollBox: HTMLElement) {
  const activeTabLink = scrollBox.querySelector('[aria-current="page"]')
  if (activeTabLink === null) {
    return
  }
  const scrollBoxRect = scrollBox.getBoundingClientRect()
  const activeTabRect = activeTabLink.getBoundingClientRect()
  const pixelsHiddenAtStart = scrollBoxRect.left + SCROLLED_TAB_EDGE_MARGIN_PIXELS - activeTabRect.left
  const pixelsHiddenAtEnd = activeTabRect.right - (scrollBoxRect.right - SCROLLED_TAB_EDGE_MARGIN_PIXELS)
  if (pixelsHiddenAtStart > 0) {
    scrollBox.scrollLeft -= pixelsHiddenAtStart
  } else if (pixelsHiddenAtEnd > 0) {
    scrollBox.scrollLeft += pixelsHiddenAtEnd
  }
}

// The icons show only when the bar is at least 36rem wide. The page shares the
// screen with the session panel, so the bar is often narrower than the screen, and
// six labels with icons do not fit in it. A container query reads the bar's own
// width, where a screen breakpoint would not.
function PlanSectionTabLabel({ iconName, label }: { iconName: string; label: string }) {
  return (
    <>
      <span className="hidden @xl:inline-flex">
        <MaterialIcon size="md" name={iconName} />
      </span>
      <span>{label}</span>
    </>
  )
}

// The row of tabs under the plan title. Each tab is a link to its own address under `/plans/:planId`, so the
// left sidebar and the session panel stay where they are while the person moves
// between the parts of one plan. Every tab is open from the start, because a
// person can fill in any part of a plan in any order. The bar sticks to the top
// of the page while the tab's content scrolls under it. When the session drawer leaves the page
// too little room for every tab, the row scrolls sideways and fades at each edge
// that hides tabs, so the cut-off tabs read as "more this way". Opening a tab
// that is cut off, such as Notes on a narrow page, scrolls the bar to it, so
// the selected tab is always the one in view.
export function PlanSectionBar({ plan }: PlanSectionBarProps) {
  const { scrollRef, fadeClassName } = useHorizontalScrollEdges()
  const { pathname } = useLocation()
  useEffect(() => {
    if (scrollRef.current !== null) {
      scrollActiveTabIntoView(scrollRef.current)
    }
  }, [pathname, scrollRef])
  return (
    <nav
      aria-label="Plan sections"
      className="@container sticky top-0 layer-sticky -mx-1 h-plan-section-bar border-b border-surface-container-high bg-surface-container-lowest/90 px-1 backdrop-blur-md"
    >
      <ScrollArea
        scrollDirection="horizontal"
        ref={scrollRef}
        className={`h-full ${fadeClassName}`}
      >
        <ul className="flex h-full items-center gap-1">
          {planSections.map((section) => {
            return (
              <li key={section.key} className="h-full">
                <NavLink
                  to={planSectionPathFor({ planId: plan.plan_id, section })}
                  end
                  className={({ isActive }) =>
                    `${tabLayoutClassName} ${isActive ? activeTabClassName : inactiveTabClassName}`
                  }
                >
                  <PlanSectionTabLabel iconName={section.iconName} label={section.label} />
                  <PlanSectionCount sectionKey={section.key} planId={plan.plan_id} />
                </NavLink>
              </li>
            )
          })}
        </ul>
      </ScrollArea>
    </nav>
  )
}
