import { motion, useIsPresent } from "motion/react"
import {
  createContext,
  useContext,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react"
import { useCloseOnEscape } from "../hooks/useCloseOnEscape.ts"
import { useCloseOnOutsidePointerDown } from "../hooks/useCloseOnOutsidePointerDown.ts"
import { useFocusScope } from "../hooks/useFocusScope.ts"
import { usePopoverMotionProps } from "../hooks/useOverlayMotion.ts"
import { Button } from "./Button.tsx"
import type { ContextMenuPosition } from "./contextMenuPosition.ts"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { FLOATING_MENU_CLASS_NAME, MENU_ITEM_CLASS_NAME } from "./menuClassNames.ts"
import { TruncatedText } from "./TruncatedText.tsx"

const VIEWPORT_EDGE_MARGIN_PX = 8
// The width of the menu and of every submenu (`w-64`, 16rem). A long label is cut
// off with "…" and shown in full on hover, so it does not widen the menu.
const CONTEXT_MENU_WIDTH_CLASS_NAME = "w-64"
// The width of a submenu (16rem) plus its gap to the menu. It decides whether a
// submenu has room on the right of the menu.
const SUBMENU_SPACE_PX = 256 + 4

const MENU_ITEM_TONE_CLASS_NAMES = {
  normal: "text-on-surface hover:bg-surface-container focus-visible:bg-surface-container",
  danger: "text-error hover:bg-error/10 focus-visible:bg-error/10",
}

// What the items of one menu share: which submenu is open (one at a time), the
// side submenus open on, and how to close the whole menu after a choice.
type ContextMenuState = {
  openSubmenuId: string | null
  openSubmenu: (submenuId: string | null) => void
  opensSubmenuToTheLeft: boolean
  closeMenu: () => void
}

const ContextMenuStateContext = createContext<ContextMenuState | null>(null)
// True for the items inside a submenu. Pointing at one of them must keep its
// submenu open, while pointing at an item of the menu itself closes any submenu.
const IsInsideSubmenuContext = createContext(false)

function useContextMenuState(): ContextMenuState {
  const contextMenuState = useContext(ContextMenuStateContext)
  if (contextMenuState === null) {
    throw new Error("A context menu item must be drawn inside a ContextMenu.")
  }
  return contextMenuState
}

type ContextMenuProps = {
  position: ContextMenuPosition
  // The screen reader name of the menu, such as "Mood board picture".
  ariaLabel: string
  onClose: () => void
  // The rows: `ContextMenuItem` and `ContextSubmenu`.
  children: ReactNode
}

// A menu that replaces the browser's own right-click menu. It is drawn on the page
// at the pointer, not in a dialog, so what was right-clicked stays in view behind it.
// The caller draws it inside `AnimatePresence`, so it fades in and out.
//
// The menu closes on Escape, on a press outside it, and when the window changes size
// or loses focus, because the pointer is then no longer where the menu was opened.
// Before the browser paints, the menu is moved so it never runs off the edge of the
// window, and the side its submenus open on is picked: the left when the window has
// no room on the right. For the keyboard, the arrow keys, Home and End move between
// rows (`useFocusScope`), the right arrow opens a submenu and the left arrow closes it.
export function ContextMenu({ position, ariaLabel, onClose, children }: ContextMenuProps) {
  const menuRef = useRef<HTMLDivElement>(null)
  const popoverMotionProps = usePopoverMotionProps()
  const isPresent = useIsPresent()
  const [openSubmenuId, setOpenSubmenuId] = useState<string | null>(null)
  const [opensSubmenuToTheLeft, setOpensSubmenuToTheLeft] = useState(false)
  const [shownPosition, setShownPosition] = useState(position)

  useFocusScope({ containerRef: menuRef, isActive: isPresent, shouldUseMenuKeys: true })
  useCloseOnEscape({ onClose })
  useCloseOnOutsidePointerDown({ isActive: isPresent, containerRefs: [menuRef], onPointerDownOutside: onClose })

  useEffect(() => {
    window.addEventListener("resize", onClose)
    window.addEventListener("blur", onClose)
    return () => {
      window.removeEventListener("resize", onClose)
      window.removeEventListener("blur", onClose)
    }
  }, [onClose])

  useLayoutEffect(() => {
    const menu = menuRef.current
    if (menu === null) {
      return
    }
    const menuBox = menu.getBoundingClientRect()
    const rightmostLeftPx = window.innerWidth - menuBox.width - VIEWPORT_EDGE_MARGIN_PX
    const lowestTopPx = window.innerHeight - menuBox.height - VIEWPORT_EDGE_MARGIN_PX
    const fittedLeftPx = Math.max(VIEWPORT_EDGE_MARGIN_PX, Math.min(position.leftPx, rightmostLeftPx))
    const fittedTopPx = Math.max(VIEWPORT_EDGE_MARGIN_PX, Math.min(position.topPx, lowestTopPx))
    setShownPosition({ leftPx: fittedLeftPx, topPx: fittedTopPx })
    setOpensSubmenuToTheLeft(fittedLeftPx + menuBox.width + SUBMENU_SPACE_PX > window.innerWidth)
  }, [position])

  const contextMenuState: ContextMenuState = {
    openSubmenuId,
    openSubmenu: setOpenSubmenuId,
    opensSubmenuToTheLeft,
    closeMenu: onClose,
  }
  const pointerEvents = isPresent ? undefined : ("none" as const)

  return (
    <ContextMenuStateContext.Provider value={contextMenuState}>
      <motion.div
        {...popoverMotionProps}
        ref={menuRef}
        role="menu"
        aria-label={ariaLabel}
        className={`fixed origin-top-left ${CONTEXT_MENU_WIDTH_CLASS_NAME} ${FLOATING_MENU_CLASS_NAME}`}
        style={{ top: shownPosition.topPx, left: shownPosition.leftPx, pointerEvents }}
        onContextMenu={(contextMenuEvent) => contextMenuEvent.preventDefault()}
        onKeyDown={(keyEvent) => keyEvent.stopPropagation()}
      >
        {children}
      </motion.div>
    </ContextMenuStateContext.Provider>
  )
}

type ContextMenuItemProps = {
  iconName: string
  label: string
  onSelect: () => void
  // A short note at the right end of the row, such as why the row is disabled.
  detail?: string
  isDisabled?: boolean
  // Set for a row that is on or off, such as a tag the picture has: a check mark
  // shows at the right end while it is true. Left out for a row that runs an action.
  isChecked?: boolean
  // "danger" draws the row in the error color, for a row that deletes something.
  tone?: keyof typeof MENU_ITEM_TONE_CLASS_NAMES
}

// One row of a `ContextMenu` or of a `ContextSubmenu`. Choosing it runs `onSelect`
// and closes the whole menu. Pointing at a row of the menu itself closes an open
// submenu, so only the submenu under the pointer is ever open.
export function ContextMenuItem({
  iconName,
  label,
  onSelect,
  detail,
  isDisabled = false,
  isChecked,
  tone = "normal",
}: ContextMenuItemProps) {
  const { openSubmenu, closeMenu } = useContextMenuState()
  const isInsideSubmenu = useContext(IsInsideSubmenuContext)
  const isCheckable = isChecked !== undefined

  function choose() {
    onSelect()
    closeMenu()
  }

  return (
    <Button
      type="button"
      role={isCheckable ? "menuitemcheckbox" : "menuitem"}
      aria-checked={isChecked}
      disabled={isDisabled}
      className={`${MENU_ITEM_CLASS_NAME} ${MENU_ITEM_TONE_CLASS_NAMES[tone]} disabled:cursor-not-allowed disabled:text-outline`}
      onMouseEnter={isInsideSubmenu ? undefined : () => openSubmenu(null)}
      onClick={choose}
    >
      <MaterialIcon size="md" name={iconName} className={tone === "danger" ? "" : "text-outline"} />
      <TruncatedText text={label} className="min-w-0 flex-1" />
      {detail === undefined ? null : <span className="shrink-0 text-body-sm">{detail}</span>}
      {isChecked === true ? <MaterialIcon size="md" name="check" className="text-primary" /> : null}
    </Button>
  )
}

type ContextSubmenuProps = {
  iconName: string
  label: string
  // The screen reader name of the submenu, such as "Choose a folder".
  submenuAriaLabel: string
  // The rows of the submenu: `ContextMenuItem`s, or a sentence while they load.
  children: ReactNode
}

// A row of a `ContextMenu` that opens a second menu beside it. The submenu opens when
// the pointer is over the row, when the row is pressed, or with the right arrow key,
// and the left arrow key closes it and puts focus back on the row. A long submenu
// scrolls. The submenu starts level with its row, and is moved up just enough to
// stay inside the window when the row is near the bottom, because otherwise its
// last rows (such as the last folders) would be cut off by the window's edge.
export function ContextSubmenu({ iconName, label, submenuAriaLabel, children }: ContextSubmenuProps) {
  const submenuId = useId()
  const triggerRef = useRef<HTMLButtonElement>(null)
  const submenuRef = useRef<HTMLDivElement>(null)
  // How far the submenu is moved up from its row, in pixels (0 or less).
  const [submenuTopOffsetPx, setSubmenuTopOffsetPx] = useState(0)
  const { openSubmenuId, openSubmenu, opensSubmenuToTheLeft } = useContextMenuState()
  const isOpen = openSubmenuId === submenuId
  const submenuSideClassName = opensSubmenuToTheLeft ? "right-full mr-1" : "left-full ml-1"

  // Runs whenever the rows change while the submenu is open, before the browser
  // paints, because the submenu's height changes when its rows arrive (folders are
  // read when the menu opens). The offset is set only when it changes, so this settles.
  useLayoutEffect(() => {
    const submenu = submenuRef.current
    if (!isOpen || submenu === null) {
      return
    }
    const submenuBox = submenu.getBoundingClientRect()
    const levelWithRowTopPx = submenuBox.top - submenuTopOffsetPx
    const overflowBelowWindowPx = levelWithRowTopPx + submenuBox.height + VIEWPORT_EDGE_MARGIN_PX - window.innerHeight
    const highestOffsetPx = VIEWPORT_EDGE_MARGIN_PX - levelWithRowTopPx
    const fittedOffsetPx = Math.min(0, Math.max(-overflowBelowWindowPx, highestOffsetPx))
    if (fittedOffsetPx !== submenuTopOffsetPx) {
      setSubmenuTopOffsetPx(fittedOffsetPx)
    }
  }, [isOpen, children, submenuTopOffsetPx])

  return (
    <div
      className="relative"
      onMouseEnter={() => openSubmenu(submenuId)}
      onKeyDown={(keyEvent) => {
        if (keyEvent.key === "ArrowRight") {
          openSubmenu(submenuId)
        }
        if (keyEvent.key === "ArrowLeft" && isOpen) {
          openSubmenu(null)
          triggerRef.current?.focus()
        }
      }}
    >
      <Button
        ref={triggerRef}
        type="button"
        role="menuitem"
        aria-haspopup="menu"
        aria-expanded={isOpen}
        className={`${MENU_ITEM_CLASS_NAME} ${MENU_ITEM_TONE_CLASS_NAMES.normal}`}
        onClick={() => openSubmenu(isOpen ? null : submenuId)}
      >
        <MaterialIcon size="md" name={iconName} className="text-outline" />
        <span className="flex-1">{label}</span>
        <MaterialIcon size="md" name="chevron_right" className="text-outline" />
      </Button>
      {isOpen ? (
        <div
          ref={submenuRef}
          role="menu"
          aria-label={submenuAriaLabel}
          style={{ top: submenuTopOffsetPx }}
          className={`absolute ${submenuSideClassName} scroll-area max-h-96 overflow-y-auto ${CONTEXT_MENU_WIDTH_CLASS_NAME} ${FLOATING_MENU_CLASS_NAME}`}
        >
          <IsInsideSubmenuContext.Provider value={true}>{children}</IsInsideSubmenuContext.Provider>
        </div>
      ) : null}
    </div>
  )
}
