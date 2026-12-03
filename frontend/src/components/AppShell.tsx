import { AnimatePresence, motion } from "motion/react"
import {
  useRef,
  useState,
  type KeyboardEvent,
  type MouseEvent,
  type PointerEvent,
  type ReactNode,
} from "react"
import { Link, useLocation } from "react-router-dom"
import type { PlanListItem } from "../api/types.ts"
import {
  collapsedSidebarWidthPx,
  maximumSidebarWidthPx,
  minimumSidebarWidthPx,
  sidebarResizeStepPx,
  useSidebarWidth,
} from "../hooks/useSidebarWidth.ts"
import { useDelayedPointerHover } from "../hooks/useDelayedPointerHover.ts"
import { useActiveParticipantCount } from "../hooks/useParticipants.ts"
import { useGearItemCount } from "../hooks/useGearItemCount.ts"
import { useSidebarCollapsed } from "../hooks/useSidebarCollapsed.ts"
import { useSidebarPlans } from "../hooks/useSidebarPlans.ts"
import { useWindowWidthClass, useWindowWidthPixels } from "../hooks/useWindowWidth.ts"
import { Collapsible } from "./Collapsible.tsx"
import { SessionPanel } from "./sessions/SessionPanel.tsx"
import { useSessionPanel } from "../contexts/sessionPanelContext.ts"
import { CursorGlow } from "./CursorGlow.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { PANEL_CONTENT_FADE_SECONDS, PANEL_TOGGLE_DURATION_SECONDS, PANEL_TOGGLE_EASE } from "../panelMotion.ts"
import { ScrollArea } from "./ScrollArea.tsx"
import { SidebarPlanList } from "./SidebarPlanList.tsx"
import { SidebarProfileMenu } from "./SidebarProfileMenu.tsx"
import { ShellLayoutContext } from "./shellLayout.ts"
import { Button } from "./Button.tsx"
import { TruncatedText } from "./TruncatedText.tsx"
import { useDurationSecondsUnlessReducedMotion } from "../hooks/useDurationSecondsUnlessReducedMotion.ts"
import { useCloseOnEscape } from "../hooks/useCloseOnEscape.ts"

// The id the "Skip to content" link jumps to: the scrolling page area beside the sidebar.
const PAGE_CONTENT_ID = "page-content"

type AppShellProps = {
  children: ReactNode
}

const activeItemClassName =
  "bg-primary-container/15 font-medium text-primary ring-1 ring-primary-container/25"
const inactiveItemClassName =
  "text-on-surface-variant hover:bg-surface-container hover:text-on-surface"

type SidebarResizeHandleProps = {
  isResizingSidebar: boolean
  sidebarWidthPx: number
  onSidebarWidthPxChange: (sidebarWidthPx: number) => void
  onResizingChange: (isResizingSidebar: boolean) => void
}

function SidebarResizeHandle({
  isResizingSidebar,
  sidebarWidthPx,
  onSidebarWidthPxChange,
  onResizingChange,
}: SidebarResizeHandleProps) {
  const isResizingSidebarRef = useRef(false)

  function beginSidebarResize(event: PointerEvent<HTMLDivElement>) {
    event.preventDefault()
    isResizingSidebarRef.current = true
    onResizingChange(true)
    event.currentTarget.setPointerCapture(event.pointerId)
  }

  function updateSidebarResize(event: PointerEvent<HTMLDivElement>) {
    if (!isResizingSidebarRef.current) {
      return
    }
    onSidebarWidthPxChange(event.clientX)
  }

  function endSidebarResize() {
    if (!isResizingSidebarRef.current) {
      return
    }
    isResizingSidebarRef.current = false
    onResizingChange(false)
  }

  function handleResizeKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "ArrowLeft") {
      event.preventDefault()
      onSidebarWidthPxChange(sidebarWidthPx - sidebarResizeStepPx)
      return
    }
    if (event.key === "ArrowRight") {
      event.preventDefault()
      onSidebarWidthPxChange(sidebarWidthPx + sidebarResizeStepPx)
      return
    }
    if (event.key === "Home") {
      event.preventDefault()
      onSidebarWidthPxChange(minimumSidebarWidthPx)
      return
    }
    if (event.key === "End") {
      event.preventDefault()
      onSidebarWidthPxChange(maximumSidebarWidthPx)
    }
  }

  const resizeLineClassName = isResizingSidebar
    ? "bg-primary"
    : "bg-transparent group-hover:bg-primary group-focus-visible:bg-primary"

  return (
    <div
      role="separator"
      aria-orientation="vertical"
      aria-label="Resize navigation"
      aria-valuemin={minimumSidebarWidthPx}
      aria-valuemax={maximumSidebarWidthPx}
      aria-valuenow={sidebarWidthPx}
      tabIndex={0}
      className="group absolute inset-y-0 -right-1 layer-raised w-2 cursor-col-resize touch-none"
      onPointerDown={beginSidebarResize}
      onPointerMove={updateSidebarResize}
      onPointerUp={endSidebarResize}
      onPointerCancel={endSidebarResize}
      onKeyDown={handleResizeKeyDown}
    >
      <span className={`absolute inset-y-0 left-1/2 w-px -translate-x-1/2 ${resizeLineClassName}`} />
    </div>
  )
}

type PlansNavItemProps = {
  isSidebarCollapsed: boolean
  itemLayoutClassName: string
  plansSectionIsCurrent: boolean
  sidebarPlans: PlanListItem[]
  isPlansExpanded: boolean
  onPlansExpandedChange: (isPlansExpanded: boolean) => void
}

// The Plans link with the list of plans under it. `AppShell` owns the plans
// and whether the list is expanded, because it mounts a new copy of this item
// each time the sidebar opens or closes.
function PlansNavItem({
  isSidebarCollapsed,
  itemLayoutClassName,
  plansSectionIsCurrent,
  sidebarPlans,
  isPlansExpanded,
  onPlansExpandedChange,
}: PlansNavItemProps) {
  const location = useLocation()
  const plansHeaderClassName = plansSectionIsCurrent ? activeItemClassName : inactiveItemClassName
  const showPlanNames = isPlansExpanded && !isSidebarCollapsed

  const plansHeaderClassNameWithLayout = `flex min-h-control-md w-full cursor-pointer items-center rounded-shape-sm py-2 text-body-lg transition-colors ${itemLayoutClassName} ${plansHeaderClassName}`

  return (
    <div>
      {isSidebarCollapsed ? (
        <Link
          aria-current={plansSectionIsCurrent ? "page" : undefined}
          aria-label="Plans"
          className={plansHeaderClassNameWithLayout}
          to="/plans"
        >
          <MaterialIcon name="layers" size="md" />
        </Link>
      ) : (
        <div className={plansHeaderClassNameWithLayout}>
          <Link
            aria-current={plansSectionIsCurrent ? "page" : undefined}
            className="flex min-w-0 flex-1 items-center gap-2"
            to="/plans"
          >
            <MaterialIcon name="layers" size="md" />
            <TruncatedText text="Plans" className="min-w-0 text-left" />
          </Link>
          <Button
            type="button"
            aria-expanded={isPlansExpanded}
            aria-label={isPlansExpanded ? "Collapse plan list" : "Expand plan list"}
            className="inline-flex shrink-0 cursor-pointer items-center"
            onClick={() => onPlansExpandedChange(!isPlansExpanded)}
          >
            <MaterialIcon
              name={isPlansExpanded ? "expand_more" : "chevron_right"}
              size="md"
            />
          </Button>
        </div>
      )}
      <Collapsible isOpen={showPlanNames}>
        <SidebarPlanList pathname={location.pathname} sidebarPlans={sidebarPlans} />
      </Collapsible>
    </div>
  )
}

type CountedNavItemProps = {
  isSidebarCollapsed: boolean
  itemLayoutClassName: string
  label: string
  iconName: string
  to: string
  sectionIsCurrent: boolean
  // How many records the section holds, or null while they are still loading.
  count: number | null
}

// A sidebar link with a count chip, such as Contacts (contacts the person has
// saved and not archived) or Gear (items the person owns and has not
// archived). `AppShell` loads the count, so a new copy of this item mounted
// when the sidebar opens or closes shows it at once instead of reloading it.
function CountedNavItem({
  isSidebarCollapsed,
  itemLayoutClassName,
  label,
  iconName,
  to,
  sectionIsCurrent,
  count,
}: CountedNavItemProps) {
  const itemClassName = sectionIsCurrent ? activeItemClassName : inactiveItemClassName
  const countClassName = sectionIsCurrent
    ? "bg-primary-container/20 font-semibold text-primary"
    : "bg-surface-container text-outline"
  return (
    <Link
      aria-current={sectionIsCurrent ? "page" : undefined}
      aria-label={isSidebarCollapsed ? label : undefined}
      className={`flex min-h-control-md w-full cursor-pointer items-center rounded-shape-sm py-2 text-body-lg transition-colors ${itemLayoutClassName} ${itemClassName}`}
      to={to}
    >
      <MaterialIcon name={iconName} size="md" />
      {isSidebarCollapsed ? null : (
        <>
          <TruncatedText text={label} className="min-w-0 flex-1 text-left" />
          {count === null ? null : (
            <span
              className={`inline-flex h-5 min-w-5 items-center justify-center rounded-full px-2 text-label-md ${countClassName}`}
            >
              {count}
            </span>
          )}
        </>
      )}
    </Link>
  )
}

// The frame around every app page: the sidebar on the left, the page in the
// middle, and the session panel on the right. The page scrolls on its own, so the
// panel stays in view.
//
// The sidebar opens and closes the same way as the session drawer. The
// `motion.aside` frame animates its width, and the page beside it animates its
// left padding with the same timing, so both move together. Inside the frame,
// the slim icon layout and the full layout are each drawn at their own fixed
// width and anchored to the left edge: the growing frame reveals the full
// layout instead of squeezing it, so no label re-wraps while it moves. The two
// layouts crossfade, the old one fading out before the new one fades in.
// While the user drags the resize handle, or when the operating system asks
// for reduced motion, the width changes at once.
export function AppShell({ children }: AppShellProps) {
  const location = useLocation()
  // `isSidebarCollapsed` is the choice made with the collapse button. A
  // collapsed sidebar still opens as an overlay while the pointer is over it
  // or the profile menu is open; the page content keeps the collapsed width.
  // The collapse click happens while the pointer is already over the sidebar.
  // Without `holdCollapsedUntilPointerLeaves`, that same hover would reopen
  // the panel in the same moment, and only the page content would move to the
  // collapsed width.
  const {
    isSidebarCollapsed,
    applyIsSidebarCollapsed,
    holdCollapsedUntilPointerLeaves,
    setHoldCollapsedUntilPointerLeaves,
    releaseCollapsedHold,
  } = useSidebarCollapsed()
  const { startNewPlan } = useSessionPanel()
  const {
    isPointerOver: isPointerOverSidebar,
    handlePointerEnter: handleSidebarPointerEnter,
    handlePointerLeave: handleDelayedHoverLeave,
  } = useDelayedPointerHover()
  const [isProfileMenuOpen, setIsProfileMenuOpen] = useState(false)
  // Kept here and not in the nav items, because the sidebar mounts a new copy
  // of its contents each time it opens or closes, and state held inside them
  // would reset.
  const [isPlansExpanded, setIsPlansExpanded] = useState(true)
  const sidebarPlans = useSidebarPlans()
  const gearItemCount = useGearItemCount()
  const contactCount = useActiveParticipantCount()
  const { sidebarWidthPx, applySidebarWidth, isResizingSidebar, setIsResizingSidebar } =
    useSidebarWidth()
  // The sidebar depends on the window. On a phone (compact) there is no room
  // for it beside the page, so it becomes a menu that slides over the page when
  // the menu button is pressed. On a tablet held upright (medium) it is always
  // the slim icon rail, whatever the person chose with the collapse button,
  // because the open sidebar would leave the page too narrow. From a landscape
  // tablet up (expanded) the person's own choice applies.
  const windowWidthClass = useWindowWidthClass()
  const windowWidthPixels = useWindowWidthPixels()
  const isSidebarOffCanvas = windowWidthClass === "compact"
  const isSidebarForcedCollapsed = windowWidthClass === "medium"
  const isSidebarEffectivelyCollapsed = isSidebarCollapsed || isSidebarForcedCollapsed
  const [isOffCanvasSidebarOpen, setIsOffCanvasSidebarOpen] = useState(false)
  const isOffCanvasSidebarShown = isSidebarOffCanvas && isOffCanvasSidebarOpen
  const isSidebarTemporarilyOpen =
    !holdCollapsedUntilPointerLeaves && (isPointerOverSidebar || isProfileMenuOpen)
  const isSidebarShownCollapsed = isSidebarEffectivelyCollapsed && !isSidebarTemporarilyOpen
  const inlineSidebarWidthPx = isSidebarEffectivelyCollapsed ? collapsedSidebarWidthPx : sidebarWidthPx
  const contentSidebarWidthPx = isSidebarOffCanvas ? 0 : inlineSidebarWidthPx
  const renderedSidebarWidthPx = isSidebarShownCollapsed ? collapsedSidebarWidthPx : sidebarWidthPx
  const sidebarPaddingClassName = isSidebarShownCollapsed ? "px-2 py-5" : "p-5"
  const sidebarOverlayClassName =
    isSidebarEffectivelyCollapsed && isSidebarTemporarilyOpen ? "shadow-overlay" : ""
  const shellLayout = { windowWidthClass, windowWidthPixels, sidebarContentWidthPx: contentSidebarWidthPx }
  const sidebarAnimatedToggleDurationSeconds = useDurationSecondsUnlessReducedMotion(PANEL_TOGGLE_DURATION_SECONDS)
  const sidebarToggleDurationSeconds = isResizingSidebar ? 0 : sidebarAnimatedToggleDurationSeconds
  const sidebarWidthTransition = { duration: sidebarToggleDurationSeconds, ease: PANEL_TOGGLE_EASE }
  const sidebarContentFadeSeconds = useDurationSecondsUnlessReducedMotion(PANEL_CONTENT_FADE_SECONDS)
  const collapseLabel = isSidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"
  const plansSectionIsCurrent = location.pathname.startsWith("/plans")
  const contactsSectionIsCurrent = location.pathname.startsWith("/contacts")
  const gearSectionIsCurrent = location.pathname.startsWith("/gear")

  function toggleSidebarCollapsed() {
    if (isSidebarCollapsed) {
      applyIsSidebarCollapsed(false)
      releaseCollapsedHold()
      return
    }
    applyIsSidebarCollapsed(true)
    setHoldCollapsedUntilPointerLeaves(true)
  }

  // Picking a link in the hover overlay should close it, even though the
  // pointer is still over the sidebar. Buttons (such as a plan's options menu)
  // are not selections, so they keep the overlay open.
  function handleSidebarClick(event: MouseEvent<HTMLElement>) {
    if (!isSidebarEffectivelyCollapsed) {
      return
    }
    const clickedElement = event.target as HTMLElement
    if (clickedElement.closest("a") === null) {
      return
    }
    setHoldCollapsedUntilPointerLeaves(true)
  }

  // The menu on a phone closes when a link is picked, so the page the person
  // chose is visible, and when Escape is pressed.
  function closeOffCanvasSidebarOnLinkClick(event: MouseEvent<HTMLElement>) {
    const clickedElement = event.target as HTMLElement
    if (clickedElement.closest("a") !== null) {
      setIsOffCanvasSidebarOpen(false)
    }
  }

  useCloseOnEscape({ isActive: isOffCanvasSidebarShown, onClose: () => setIsOffCanvasSidebarOpen(false) })

  // New Plan opens the session, which on a phone is a full screen sheet, so the
  // menu closes first or it would stay open behind the sheet.
  function startNewPlanAndCloseMenu() {
    startNewPlan()
    setIsOffCanvasSidebarOpen(false)
  }

  function handleSidebarPointerLeave() {
    handleDelayedHoverLeave()
    releaseCollapsedHold()
  }

  // The logo row, the nav, and the profile block, laid out either as the slim
  // icon rail or as the full sidebar.
  function renderSidebarContents(showsCollapsedLayout: boolean, isOffCanvasPanel = false) {
    const itemLayoutClassName = showsCollapsedLayout ? "justify-center px-2" : "gap-2 px-3"
    let logoRowButton: ReactNode = null
    if (isOffCanvasPanel) {
      logoRowButton = (
        <Button
          type="button"
          aria-label="Close navigation"
          className="inline-flex shrink-0 cursor-pointer items-center rounded-shape-sm p-2 text-outline transition-colors hover:bg-surface-container hover:text-on-surface"
          onClick={() => setIsOffCanvasSidebarOpen(false)}
        >
          <MaterialIcon name="close" size="md" />
        </Button>
      )
    } else if (!showsCollapsedLayout && !isSidebarForcedCollapsed) {
      logoRowButton = (
        <Button
          type="button"
          aria-label={collapseLabel}
          aria-expanded={!isSidebarCollapsed}
          className="inline-flex shrink-0 cursor-pointer items-center rounded-shape-sm p-2 text-outline transition-colors hover:bg-surface-container hover:text-on-surface"
          onClick={toggleSidebarCollapsed}
        >
          <MaterialIcon name="dock_to_right" size="md" />
        </Button>
      )
    }
    return (
      <>
        <div
          className={`flex shrink-0 items-center ${showsCollapsedLayout ? "justify-center" : "justify-between gap-2"}`}
        >
          <Link
            to="/plans"
            aria-label="GoodLight"
            className={`flex min-w-0 items-center ${showsCollapsedLayout ? "w-full justify-center" : "gap-2"}`}
          >
            <img
              alt=""
              className="h-6 w-6 shrink-0 object-contain"
              src="/app-icon-transparent.svg"
            />
            {showsCollapsedLayout ? null : (
              <TruncatedText
                text="GoodLight"
                className="text-title-lg font-medium tracking-tight text-on-surface"
              />
            )}
          </Link>
          {logoRowButton}
        </div>
        <ScrollArea className="mt-8 min-h-0 flex-1">
          <nav className="space-y-2">
            <Button
              type="button"
              aria-label="New Plan"
              className={`flex min-h-control-md w-full cursor-pointer items-center rounded-shape-sm py-2 text-body-lg transition-colors ${itemLayoutClassName} ${inactiveItemClassName}`}
              onClick={startNewPlanAndCloseMenu}
            >
              <MaterialIcon name="photo_camera" size="md" />
              {showsCollapsedLayout ? null : <span>New Plan</span>}
            </Button>
            <PlansNavItem
              isSidebarCollapsed={showsCollapsedLayout}
              itemLayoutClassName={itemLayoutClassName}
              plansSectionIsCurrent={plansSectionIsCurrent}
              sidebarPlans={sidebarPlans}
              isPlansExpanded={isPlansExpanded}
              onPlansExpandedChange={setIsPlansExpanded}
            />
            <CountedNavItem
              isSidebarCollapsed={showsCollapsedLayout}
              itemLayoutClassName={itemLayoutClassName}
              label="Contacts"
              iconName="contacts"
              to="/contacts"
              sectionIsCurrent={contactsSectionIsCurrent}
              count={contactCount}
            />
            <CountedNavItem
              isSidebarCollapsed={showsCollapsedLayout}
              itemLayoutClassName={itemLayoutClassName}
              label="Gear"
              iconName="camera"
              to="/gear"
              sectionIsCurrent={gearSectionIsCurrent}
              count={gearItemCount}
            />
          </nav>
        </ScrollArea>
        <SidebarProfileMenu
          isSidebarCollapsed={showsCollapsedLayout}
          isMenuOpen={isProfileMenuOpen}
          onMenuOpenChange={setIsProfileMenuOpen}
        />
      </>
    )
  }

  const offCanvasSidebar = (
    <>
      <header className="fixed inset-x-0 top-0 layer-sticky flex h-16 items-center gap-3 bg-surface-container-lowest px-layout-margin">
        <Button
          type="button"
          aria-label="Open navigation"
          aria-expanded={isOffCanvasSidebarShown}
          className="flex size-control-md cursor-pointer items-center justify-center rounded-shape-sm text-on-surface-variant transition-colors hover:bg-surface-container hover:text-on-surface"
          onClick={() => setIsOffCanvasSidebarOpen(true)}
        >
          <MaterialIcon name="menu" size="lg" />
        </Button>
        <Link to="/plans" aria-label="GoodLight" className="flex items-center gap-2">
          <img alt="" className="h-6 w-6 shrink-0 object-contain" src="/app-icon-transparent.svg" />
          <span className="text-title-lg font-medium tracking-tight text-on-surface">GoodLight</span>
        </Link>
      </header>
      <AnimatePresence>
        {isOffCanvasSidebarShown ? (
          <motion.div
            key="navigation-scrim"
            aria-hidden="true"
            className="fixed inset-0 layer-sidebar bg-scrim/45"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={sidebarWidthTransition}
            onClick={() => setIsOffCanvasSidebarOpen(false)}
          />
        ) : null}
        {isOffCanvasSidebarShown ? (
          <motion.aside
            key="navigation-panel"
            aria-label="Navigation"
            className="fixed top-0 left-0 layer-sidebar flex h-screen w-72 max-w-[85vw] flex-col border-r border-surface-container-high bg-surface-container-lowest p-5 shadow-overlay"
            initial={{ x: "-100%" }}
            animate={{ x: 0 }}
            exit={{ x: "-100%" }}
            transition={sidebarWidthTransition}
            onClick={closeOffCanvasSidebarOnLinkClick}
          >
            {renderSidebarContents(false, true)}
          </motion.aside>
        ) : null}
      </AnimatePresence>
    </>
  )

  return (
    <ShellLayoutContext.Provider value={shellLayout}>
    <div className="min-h-svh bg-surface-container-lowest text-on-surface antialiased selection:bg-primary-container selection:text-on-primary-container">
      <CursorGlow />
      {/* The first thing the keyboard reaches. It is hidden until it has focus, and moves the focus past the sidebar to the page. */}
      <a
        href={`#${PAGE_CONTENT_ID}`}
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:layer-menu focus:rounded-shape-sm focus:bg-primary-container focus:px-4 focus:py-2 focus:text-label-lg focus:text-on-primary-container"
      >
        Skip to content
      </a>
      {isSidebarOffCanvas ? offCanvasSidebar : (
      <motion.aside
        initial={false}
        animate={{ width: renderedSidebarWidthPx }}
        transition={sidebarWidthTransition}
        className={`fixed top-0 left-0 layer-sidebar h-screen border-r border-surface-container-high bg-surface-container-lowest transition-shadow duration-long ${sidebarOverlayClassName}`}
        onPointerEnter={handleSidebarPointerEnter}
        onPointerLeave={handleSidebarPointerLeave}
        onClick={handleSidebarClick}
      >
        <div className="absolute inset-0 overflow-hidden">
          <AnimatePresence initial={false}>
            <motion.div
              key={isSidebarShownCollapsed ? "collapsed-sidebar" : "expanded-sidebar"}
              initial={{ opacity: 0 }}
              animate={{
                opacity: 1,
                transition: { duration: sidebarContentFadeSeconds, delay: sidebarContentFadeSeconds },
              }}
              exit={{ opacity: 0, transition: { duration: sidebarContentFadeSeconds } }}
              className={`absolute inset-y-0 left-0 flex flex-col ${sidebarPaddingClassName}`}
              style={{ width: renderedSidebarWidthPx }}
            >
              {renderSidebarContents(isSidebarShownCollapsed)}
            </motion.div>
          </AnimatePresence>
        </div>
        {isSidebarShownCollapsed ? null : (
          <SidebarResizeHandle
            isResizingSidebar={isResizingSidebar}
            sidebarWidthPx={sidebarWidthPx}
            onSidebarWidthPxChange={applySidebarWidth}
            onResizingChange={setIsResizingSidebar}
          />
        )}
      </motion.aside>
      )}
      <motion.div
        initial={false}
        animate={{ paddingLeft: contentSidebarWidthPx }}
        transition={sidebarWidthTransition}
      >
        <main className="relative flex h-svh w-full gap-6 px-layout-margin pt-16 pb-20 text-on-surface window-medium:pb-6">
          <ScrollArea id={PAGE_CONTENT_ID} tabIndex={-1} className="relative min-h-0 min-w-0 flex-1 focus:outline-none">
            {children}
          </ScrollArea>
          <SessionPanel />
        </main>
      </motion.div>
    </div>
    </ShellLayoutContext.Provider>
  )
}
