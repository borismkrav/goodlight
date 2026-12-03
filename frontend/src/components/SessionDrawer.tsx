import { AnimatePresence, motion } from "motion/react"
import { siPinterest } from "simple-icons"
import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from "react"
import {
  DEFAULT_DRAWER_WIDTH_PIXELS,
  MAX_DRAWER_WIDTH_PIXELS,
  MIN_DRAWER_WIDTH_PIXELS,
  usePersistedDrawerWidth,
} from "../hooks/usePersistedDrawerWidth.ts"
import { BrandIcon } from "./BrandIcon.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { HoverTooltip } from "./HoverTooltip.tsx"
import { PANEL_CONTENT_FADE_SECONDS, PANEL_TOGGLE_DURATION_SECONDS, PANEL_TOGGLE_EASE } from "../panelMotion.ts"
import { Button } from "./Button.tsx"
import { useDelayedPointerHover } from "../hooks/useDelayedPointerHover.ts"
import type { DrawerTab } from "../contexts/sessionPanelContext.ts"
import { useShellLayout } from "./shellLayout.ts"
import { isWindowWidthAtLeast } from "../hooks/useWindowWidth.ts"
import { useDurationSecondsUnlessReducedMotion } from "../hooks/useDurationSecondsUnlessReducedMotion.ts"

type SessionDrawerProps = {
  // The user's saved choice to keep the drawer expanded beside the page.
  isExpanded: boolean
  onSetExpanded: (isExpanded: boolean) => void
  // Whether a collapsed drawer stays open as an overlay after the pointer leaves it.
  isOverlayHeldOpen: boolean
  onSetOverlayHeldOpen: (isHeldOpen: boolean) => void
  // On a phone or a tablet held upright the list of sessions and the open session do
  // not fit side by side, so the drawer shows one at a time. True shows the list.
  isSessionListShownAlone: boolean
  onSetSessionListShownAlone: (isShownAlone: boolean) => void
  activeTab: DrawerTab
  onSelectTab: (tab: DrawerTab) => void
  // The number of sessions the rail lists and of history versions, shown on their tabs.
  sessionCount: number
  historyCount: number
  // The History tab's body, or null to leave the History tab out. History
  // belongs to a plan, so it only shows on a plan's page.
  historyView: ReactNode | null
  // True on a plan's page, where the Pinterest tab opens. Elsewhere the tab and its
  // icon stay in place but are greyed out, with a tooltip that says why.
  isPinterestAvailable: boolean
  // The Pinterest tab's body: the search box and the grid of pictures.
  pinterestView: ReactNode
  // The cards that pick which sessions the rail lists, shown above the list whenever the list is visible.
  filterSelector: ReactNode
  // The list of sessions, shown on the left of the open drawer.
  rail: ReactNode
  // The open session: its scrolling turns and the reply box. The drawer only frames it.
  children: ReactNode
}

const KEYBOARD_RESIZE_STEP_PIXELS = 24
const CLOSED_DRAWER_WIDTH_PIXELS = 48

// The drawer is only kept beside the page when the page keeps at least this
// much room. Without the check, a window of 1000px with the sidebar open and a
// 660px drawer pinned would leave the page 100px wide. 480px is about what the
// plan's tab bar needs to show half of its tabs: below it the page is cramped
// enough that the drawer opens as an overlay instead of squeezing the page.
const MINIMUM_PAGE_AREA_PIXELS = 480
// The space the shell leaves on both sides of the page row (`px-layout-margin`
// at its widest, 2rem each) and between the page and the drawer (`gap-6`).
const WIDE_WINDOW_SIDE_MARGINS_PIXELS = 64
const PAGE_TO_DRAWER_GAP_PIXELS = 24
// The list of sessions sits beside the open session only when the open session keeps at
// least this much width. The reply box shares its row with the audio note and
// Send buttons, so in the 560px default drawer with the 224px list beside it,
// the typing area was about 140px and showed one or two words per line. Below
// this width the list and the session take turns, with "Show all sessions" to switch,
// as they already do on a narrow window; widening the drawer brings the list
// back beside the session.
const MINIMUM_OPEN_SESSION_WIDTH_PIXELS = 400
// The width of the list of sessions: `w-session-list-rail` in `SessionRail.tsx`, which is
// `--spacing-session-list-rail` in `index.css`. Change both together.
const SESSION_LIST_RAIL_WIDTH_PIXELS = 224

const DRAWER_HEADER_CLASS_NAME =
  "flex shrink-0 items-center justify-between gap-3 border-b border-surface-container-high/60 bg-surface-container/70 px-4 pt-3"
// What the greyed-out Pinterest tab and icon say when they are hovered.
const PINTEREST_UNAVAILABLE_LABEL = "Open a plan to use Pinterest"

const DRAWER_ICON_BUTTON_CLASS_NAME =
  "flex size-control-sm cursor-pointer items-center justify-center rounded-shape-sm text-outline transition-colors hover:bg-surface-container-high hover:text-on-surface"

type DrawerTabButtonProps = {
  icon: ReactNode
  label: string
  count: number
  isActive: boolean
  // A disabled tab is greyed out and cannot be opened. It is marked `aria-disabled` and
  // not given the `disabled` attribute: a browser sends no hover events for a disabled
  // button, so its tooltip, which says why it is disabled, would never show.
  isDisabled?: boolean
  onSelect: () => void
}

// One tab of the drawer's header. The active tab has an amber underline.
function DrawerTabButton({ icon, label, count, isActive, isDisabled = false, onSelect }: DrawerTabButtonProps) {
  let tabClassName = "cursor-pointer border-transparent font-medium text-outline hover:text-on-surface"
  if (isActive) {
    tabClassName = "cursor-pointer border-primary font-semibold text-primary"
  }
  if (isDisabled) {
    tabClassName = "cursor-not-allowed border-transparent font-medium text-outline opacity-40"
  }
  return (
    <Button
      type="button"
      role="tab"
      aria-selected={isActive}
      aria-disabled={isDisabled}
      className={`flex items-center gap-2 border-b-2 pb-3 text-label-lg transition-colors ${tabClassName}`}
      onClick={isDisabled ? undefined : onSelect}
    >
      {icon}
      <span>{label}</span>
      {count > 0 ? (
        <span className="inline-flex items-center justify-center rounded-full bg-surface-container-high px-2 font-mono text-body-sm text-outline">
          {count}
        </span>
      ) : null}
    </Button>
  )
}

// The sessions beside every page. Collapsed, it is a slim rail. Open, it holds the
// session filter on top, the list of sessions on the left and, on the right, the open
// session's turns, its cards, and its reply box.
//
// It behaves like the left sidebar. Expanded, it sits beside the page and the
// page makes room for it. Collapsed, it opens as an overlay over the page while
// the pointer is over it, and the page does not move. A click inside the
// overlay holds it open after the pointer leaves, so the user can keep working
// in the session; a click anywhere outside the drawer closes it again. Dialogs and
// menus that the session opens are drawn outside the drawer's HTML (React
// portals), so "inside" is decided from React's event path, which still counts
// them as part of the drawer, and not from the HTML tree.
//
// Two boxes make that work. The outer `motion.div` stays in the page's row and
// reserves the rail's width, or the full width when expanded. The
// `motion.aside` inside it is anchored to the right edge and animates its own
// width, so an overlay grows to the left over the page. The open content has a
// fixed width and is anchored to the right edge, so it is revealed by the
// growing frame and does not re-wrap while it grows. The width follows the
// pointer with no animation while the user drags the resize handle. The timing
// comes from `panelMotion.ts`, which the left sidebar uses too. With reduced
// motion asked for by the operating system, the drawer opens and closes at once.
//
// The drawer adapts to the window, using the width class from `ShellLayout`.
// It is only pinned beside the page when the window is a landscape tablet or
// wider and the page keeps `MINIMUM_PAGE_AREA_PIXELS`; otherwise a pinned
// choice is treated as collapsed, and the choice comes back when the window
// grows. On a tablet held upright, and whenever the drawer is too narrow to
// leave the open session `MINIMUM_OPEN_SESSION_WIDTH_PIXELS` beside the list, the list
// of sessions and the open session share one pane, with a button to switch between
// them. On a phone the drawer is a
// round button in the corner that opens a full screen sheet.
export function SessionDrawer({
  isExpanded,
  onSetExpanded,
  isOverlayHeldOpen,
  onSetOverlayHeldOpen,
  isSessionListShownAlone,
  onSetSessionListShownAlone,
  activeTab,
  onSelectTab,
  sessionCount,
  historyCount,
  historyView,
  isPinterestAvailable,
  pinterestView,
  filterSelector,
  rail,
  children,
}: SessionDrawerProps) {
  const showHistoryTab = historyView !== null
  const { drawerWidthPixels, setDrawerWidth, saveDrawerWidth } = usePersistedDrawerWidth()
  const [isResizing, setIsResizing] = useState(false)
  const {
    isPointerOver: isPointerOverDrawer,
    handlePointerEnter: handlePointerEnterDrawer,
    handlePointerLeave: handleDelayedHoverLeave,
  } = useDelayedPointerHover()
  // The collapse click happens while the pointer is already over the drawer.
  // Without this hold, that same hover would reopen it as an overlay at once.
  const [holdClosedUntilPointerLeaves, setHoldClosedUntilPointerLeaves] = useState(false)
  // The last pointer press that React delivered to the drawer, portals
  // included. The document listener compares against it to tell a press
  // inside the drawer from a press outside it.
  const pointerDownInsideDrawerRef = useRef<globalThis.PointerEvent | null>(null)
  const animatedToggleDurationSeconds = useDurationSecondsUnlessReducedMotion(PANEL_TOGGLE_DURATION_SECONDS)
  const toggleDurationSeconds = isResizing ? 0 : animatedToggleDurationSeconds
  const widthTransition = { duration: toggleDurationSeconds, ease: PANEL_TOGGLE_EASE }
  const contentFadeSeconds = useDurationSecondsUnlessReducedMotion(PANEL_CONTENT_FADE_SECONDS)
  const { windowWidthClass, windowWidthPixels, sidebarContentWidthPx } = useShellLayout()
  const isCompactWindow = windowWidthClass === "compact"
  const isWideWindow = isWindowWidthAtLeast({ windowWidthClass, minimumClass: "expanded" })
  const openSessionWidthBesideListPixels = drawerWidthPixels - SESSION_LIST_RAIL_WIDTH_PIXELS
  const isSessionListBesideSession = isWideWindow && openSessionWidthBesideListPixels >= MINIMUM_OPEN_SESSION_WIDTH_PIXELS
  const pageAreaWhenPinnedPixels =
    windowWidthPixels - sidebarContentWidthPx - WIDE_WINDOW_SIDE_MARGINS_PIXELS - PAGE_TO_DRAWER_GAP_PIXELS - drawerWidthPixels
  const canPinDrawer = isWideWindow && pageAreaWhenPinnedPixels >= MINIMUM_PAGE_AREA_PIXELS
  const isPinned = isExpanded && canPinDrawer
  const isOpenFromHover = isPointerOverDrawer && !holdClosedUntilPointerLeaves
  const isShownOpen = isPinned || isOverlayHeldOpen || isOpenFromHover
  const isShownAsOverlay = isShownOpen && !isPinned
  const shownWidthPixels = isShownOpen ? drawerWidthPixels : CLOSED_DRAWER_WIDTH_PIXELS
  const reservedWidthPixels = isPinned ? drawerWidthPixels : CLOSED_DRAWER_WIDTH_PIXELS
  const drawerShadowClassName = isShownAsOverlay ? "shadow-overlay" : "shadow-floating"
  const pinterestRailButtonClassName = isPinterestAvailable
    ? "cursor-pointer text-primary hover:bg-surface-container"
    : "cursor-not-allowed text-outline opacity-40"
  const expandToggleLabel = isExpanded ? "Collapse drawer" : "Keep drawer expanded"

  // A pinned drawer needs no overlay, so a hold requested while it was pinned
  // (the session buttons always request one) is dropped. Without this, making the
  // window narrower later would pop the drawer open over the page by itself.
  useEffect(() => {
    if (isPinned && isOverlayHeldOpen) {
      onSetOverlayHeldOpen(false)
    }
  }, [isPinned, isOverlayHeldOpen, onSetOverlayHeldOpen])

  // While an overlay is held open, a press anywhere outside the drawer closes
  // it. This listener sits on `document`, so it runs after React has handled
  // the same press; a press inside the drawer has already been recorded by
  // `recordPointerDownInsideDrawer` by then.
  useEffect(() => {
    if (isPinned || isCompactWindow || !isOverlayHeldOpen) {
      return
    }
    function closeOverlayOnPointerDownOutside(pointerEvent: globalThis.PointerEvent) {
      const pointerDownStartedInsideDrawer = pointerEvent === pointerDownInsideDrawerRef.current
      if (pointerDownStartedInsideDrawer) {
        return
      }
      onSetOverlayHeldOpen(false)
    }
    document.addEventListener("pointerdown", closeOverlayOnPointerDownOutside)
    return () => {
      document.removeEventListener("pointerdown", closeOverlayOnPointerDownOutside)
    }
  }, [isPinned, isCompactWindow, isOverlayHeldOpen, onSetOverlayHeldOpen])

  // A press inside a collapsed drawer means the user is working in it, so the
  // overlay stays open after the pointer leaves.
  function recordPointerDownInsideDrawer(pointerEvent: PointerEvent<HTMLElement>) {
    pointerDownInsideDrawerRef.current = pointerEvent.nativeEvent
    if (!isPinned) {
      onSetOverlayHeldOpen(true)
    }
  }

  function handlePointerLeaveDrawer() {
    handleDelayedHoverLeave()
    setHoldClosedUntilPointerLeaves(false)
  }

  function collapseDrawer() {
    onSetExpanded(false)
    onSetOverlayHeldOpen(false)
    setHoldClosedUntilPointerLeaves(true)
  }

  function keepDrawerExpanded() {
    onSetExpanded(true)
    onSetOverlayHeldOpen(false)
  }

  // The rail's buttons are how a keyboard or touch user, who has no hover,
  // opens the collapsed drawer.
  function openOverlayOnTab(drawerTab: DrawerTab) {
    onSelectTab(drawerTab)
    onSetOverlayHeldOpen(true)
  }

  // A collapsed drawer also opens by itself when the pointer rests on it, and
  // the icon the pointer rests on disappears when it does. The drawer shows
  // `activeTab` when it opens, so pointing at an icon selects that icon's tab
  // first, and the hover opens the drawer on the tab the person pointed at.
  // Without this it opens on whichever tab was selected last, usually
  // Sessions, and the person has to find the tab again.
  function selectTabOfPointedRailIcon(drawerTab: DrawerTab) {
    onSelectTab(drawerTab)
  }

  // The drawer sits on the right, so dragging its left edge to the left makes
  // it wider. Pointer capture keeps the drag going when the pointer leaves the
  // thin handle.
  function startResizing(pointerEvent: PointerEvent<HTMLDivElement>) {
    pointerEvent.preventDefault()
    const handle = pointerEvent.currentTarget
    handle.setPointerCapture(pointerEvent.pointerId)
    setIsResizing(true)
    const startPointerX = pointerEvent.clientX
    const startWidthPixels = drawerWidthPixels
    let latestWidthPixels = startWidthPixels
    function resize(moveEvent: globalThis.PointerEvent) {
      latestWidthPixels = startWidthPixels + (startPointerX - moveEvent.clientX)
      setDrawerWidth(latestWidthPixels)
    }
    function stopResizing() {
      handle.removeEventListener("pointermove", resize)
      handle.removeEventListener("pointerup", stopResizing)
      handle.removeEventListener("pointercancel", stopResizing)
      setIsResizing(false)
      saveDrawerWidth(latestWidthPixels)
    }
    handle.addEventListener("pointermove", resize)
    handle.addEventListener("pointerup", stopResizing)
    handle.addEventListener("pointercancel", stopResizing)
  }

  function resizeWithKeyboard(keyEvent: KeyboardEvent<HTMLDivElement>) {
    if (keyEvent.key === "ArrowLeft") {
      keyEvent.preventDefault()
      saveDrawerWidth(drawerWidthPixels + KEYBOARD_RESIZE_STEP_PIXELS)
    } else if (keyEvent.key === "ArrowRight") {
      keyEvent.preventDefault()
      saveDrawerWidth(drawerWidthPixels - KEYBOARD_RESIZE_STEP_PIXELS)
    }
  }

  const tabList = (
    <div role="tablist" className="flex items-center gap-6">
      <DrawerTabButton
        icon={<MaterialIcon name="neurology" size="md" />}
        label="Sessions"
        count={sessionCount}
        isActive={activeTab === "sessions"}
        onSelect={() => onSelectTab("sessions")}
      />
      {showHistoryTab ? (
        <DrawerTabButton
          icon={<MaterialIcon name="history" size="md" />}
          label="History"
          count={historyCount}
          isActive={activeTab === "history"}
          onSelect={() => onSelectTab("history")}
        />
      ) : null}
      <HoverTooltip label={PINTEREST_UNAVAILABLE_LABEL} isDisabled={isPinterestAvailable} className="inline-flex">
        <DrawerTabButton
          icon={<BrandIcon brandIcon={siPinterest} size="md" />}
          label="Pinterest"
          count={0}
          isActive={activeTab === "pinterest"}
          isDisabled={!isPinterestAvailable}
          onSelect={() => onSelectTab("pinterest")}
        />
      </HoverTooltip>
    </div>
  )

  // Beside a wide session the list is a column on the left. When the drawer is too
  // narrow for both, one fills the drawer and this button switches to the other.
  const sessionListToggleLabel = isSessionListShownAlone ? "Back to the session" : "Show all sessions"
  const sessionListToggleButton =
    isSessionListBesideSession || activeTab !== "sessions" ? null : (
      <HoverTooltip label={sessionListToggleLabel} className="inline-flex">
        <Button
          type="button"
          aria-label={sessionListToggleLabel}
          aria-pressed={isSessionListShownAlone}
          className={DRAWER_ICON_BUTTON_CLASS_NAME}
          onClick={() => onSetSessionListShownAlone(!isSessionListShownAlone)}
        >
          <MaterialIcon name={isSessionListShownAlone ? "chat" : "list"} size="md" />
        </Button>
      </HoverTooltip>
    )

  const openSessionPane = <div className="@container/page flex min-h-0 min-w-0 flex-1 flex-col">{children}</div>
  const sessionListPaneAlone = (
    <div className="flex min-h-0 flex-1 flex-col [&>aside]:min-h-0 [&>aside]:w-full [&>aside]:flex-1 [&>aside]:border-r-0">
      {rail}
    </div>
  )
  let sessionsPaneContent = openSessionPane
  if (isSessionListBesideSession) {
    sessionsPaneContent = (
      <>
        {rail}
        {openSessionPane}
      </>
    )
  } else if (isSessionListShownAlone) {
    sessionsPaneContent = sessionListPaneAlone
  }
  // The filter picks which sessions the list shows, so it appears only while the list does.
  const isSessionListVisible = isSessionListBesideSession || isSessionListShownAlone
  const sessionsTabBody = (
    <>
      {isSessionListVisible ? filterSelector : null}
      <div className="flex min-h-0 flex-1 overflow-hidden">{sessionsPaneContent}</div>
    </>
  )
  let drawerBody = sessionsTabBody
  if (showHistoryTab && activeTab === "history") {
    drawerBody = (
      <div className="flex min-h-0 flex-1 flex-col overflow-hidden bg-surface-container-low/40">{historyView}</div>
    )
  }
  if (isPinterestAvailable && activeTab === "pinterest") {
    drawerBody = (
      <div className="flex min-h-0 flex-1 flex-col overflow-hidden bg-surface-container-low/40">{pinterestView}</div>
    )
  }

  // On a phone the drawer takes no room beside the page. A round button in the
  // corner opens the sessions as a sheet over the whole screen, with a close button.
  if (isCompactWindow) {
    return (
      <AnimatePresence>
        {isOverlayHeldOpen ? (
          <motion.section
            key="session-sheet"
            aria-label="Sessions"
            className="fixed inset-0 layer-drawer flex flex-col bg-surface-container-low"
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 24 }}
            transition={widthTransition}
          >
            <div className={DRAWER_HEADER_CLASS_NAME}>
              {tabList}
              <div className="mb-2 flex items-center gap-1">
                {sessionListToggleButton}
                <Button
                  type="button"
                  aria-label="Close sessions"
                  className={DRAWER_ICON_BUTTON_CLASS_NAME}
                  onClick={() => onSetOverlayHeldOpen(false)}
                >
                  <MaterialIcon name="close" size="md" />
                </Button>
              </div>
            </div>
            {drawerBody}
          </motion.section>
        ) : (
          <Button
            key="session-button"
            type="button"
            className="fixed right-4 bottom-4 layer-drawer flex h-control-lg cursor-pointer items-center justify-center gap-2 rounded-full bg-primary-container px-5 text-label-lg font-medium text-on-primary-container shadow-floating transition-colors hover:bg-primary-fixed-dim"
            onClick={() => openOverlayOnTab("sessions")}
          >
            {/* A word next to the icon: a lone brain icon did not tell a first-time
                visitor that this is where the assistant is. */}
            <MaterialIcon name="chat" size="md" />
            <span>Session</span>
          </Button>
        )}
      </AnimatePresence>
    )
  }

  return (
    <motion.div
      initial={false}
      animate={{ width: reservedWidthPixels }}
      transition={widthTransition}
      className="relative min-h-0 max-w-[80vw] shrink-0 self-stretch"
    >
      <motion.aside
        aria-label="Sessions"
        initial={false}
        animate={{ width: shownWidthPixels }}
        transition={widthTransition}
        className={`absolute inset-y-0 right-0 layer-drawer max-w-[80vw] overflow-hidden rounded-shape-md border border-surface-container-high/60 bg-surface-container-low transition-shadow duration-long ${drawerShadowClassName}`}
        onPointerEnter={handlePointerEnterDrawer}
        onPointerLeave={handlePointerLeaveDrawer}
        onPointerDownCapture={recordPointerDownInsideDrawer}
      >
        <AnimatePresence initial={false}>
          {isShownOpen ? (
            <motion.div
              key="open-drawer"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1, transition: { duration: contentFadeSeconds, delay: contentFadeSeconds } }}
              exit={{ opacity: 0, transition: { duration: contentFadeSeconds } }}
              style={{ width: drawerWidthPixels }}
              className="absolute inset-y-0 right-0 flex max-w-[80vw] flex-col"
            >
              <div
                role="separator"
                aria-orientation="vertical"
                aria-label="Resize sessions"
                aria-valuenow={drawerWidthPixels}
                aria-valuemin={MIN_DRAWER_WIDTH_PIXELS}
                aria-valuemax={MAX_DRAWER_WIDTH_PIXELS}
                tabIndex={0}
                className="absolute inset-y-0 left-0 layer-raised w-1.5 cursor-col-resize touch-none bg-transparent transition-colors hover:bg-primary/30 focus-visible:bg-primary/40 focus-visible:outline-none active:bg-primary/40"
                onPointerDown={startResizing}
                onKeyDown={resizeWithKeyboard}
                onDoubleClick={() => saveDrawerWidth(DEFAULT_DRAWER_WIDTH_PIXELS)}
              />
              <div className={DRAWER_HEADER_CLASS_NAME}>
                {tabList}
                <div className="mb-2 flex items-center gap-1">
                  {sessionListToggleButton}
                  {canPinDrawer ? (
                    <HoverTooltip label={expandToggleLabel} className="inline-flex">
                      <Button
                        type="button"
                        aria-label={expandToggleLabel}
                        aria-expanded={isExpanded}
                        className={DRAWER_ICON_BUTTON_CLASS_NAME}
                        onClick={isExpanded ? collapseDrawer : keepDrawerExpanded}
                      >
                        <MaterialIcon name="dock_to_right" size="md" />
                      </Button>
                    </HoverTooltip>
                  ) : null}
                </div>
              </div>
              {drawerBody}
            </motion.div>
          ) : (
            <motion.div
              key="closed-drawer"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1, transition: { duration: contentFadeSeconds, delay: contentFadeSeconds } }}
              exit={{ opacity: 0, transition: { duration: contentFadeSeconds } }}
              className="absolute inset-y-0 right-0 flex flex-col"
              style={{ width: CLOSED_DRAWER_WIDTH_PIXELS }}
            >
              <Button
                type="button"
                aria-label="Sessions"
                className="flex w-full cursor-pointer flex-col items-center pb-1 pt-4 text-primary transition-colors hover:bg-surface-container"
                onPointerEnter={() => selectTabOfPointedRailIcon("sessions")}
                onClick={() => openOverlayOnTab("sessions")}
              >
                <HoverTooltip label="Sessions" placement="left" className="flex">
                  <span className="flex h-8 w-8 items-center justify-center rounded-shape-sm bg-primary-container/15">
                    <MaterialIcon name="neurology" size="md" />
                  </span>
                </HoverTooltip>
              </Button>
              {showHistoryTab ? (
                <Button
                  type="button"
                  aria-label="History"
                  className="flex w-full cursor-pointer flex-col items-center pb-2 pt-1 text-primary transition-colors hover:bg-surface-container"
                  onPointerEnter={() => selectTabOfPointedRailIcon("history")}
                  onClick={() => openOverlayOnTab("history")}
                >
                  <HoverTooltip label="History" placement="left" className="flex">
                    <span className="flex h-8 w-8 items-center justify-center rounded-shape-sm bg-primary-container/15">
                      <MaterialIcon name="history" size="md" />
                    </span>
                  </HoverTooltip>
                </Button>
              ) : null}
              <HoverTooltip
                label={isPinterestAvailable ? "Pinterest" : PINTEREST_UNAVAILABLE_LABEL}
                placement="left"
                className="flex w-full"
              >
                <Button
                  type="button"
                  aria-label="Pinterest"
                  aria-disabled={!isPinterestAvailable}
                  className={`flex w-full flex-col items-center pb-2 pt-1 transition-colors ${pinterestRailButtonClassName}`}
                  onPointerEnter={isPinterestAvailable ? () => selectTabOfPointedRailIcon("pinterest") : undefined}
                  onClick={isPinterestAvailable ? () => openOverlayOnTab("pinterest") : undefined}
                >
                  <span className="flex h-8 w-8 items-center justify-center rounded-shape-sm bg-primary-container/15">
                    <BrandIcon brandIcon={siPinterest} size="md" />
                  </span>
                </Button>
              </HoverTooltip>
            </motion.div>
          )}
        </AnimatePresence>
      </motion.aside>
    </motion.div>
  )
}
