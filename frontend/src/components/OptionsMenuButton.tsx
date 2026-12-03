import { AnimatePresence, motion, useIsPresent } from "motion/react"
import { useEffect, useLayoutEffect, useRef, useState } from "react"
import { createPortal } from "react-dom"
import { useCloseOnOutsidePointerDown } from "../hooks/useCloseOnOutsidePointerDown.ts"
import { useFocusScope } from "../hooks/useFocusScope.ts"
import { usePopoverMotionProps } from "../hooks/useOverlayMotion.ts"
import { HoverTooltip } from "./HoverTooltip.tsx"
import { FLOATING_MENU_CLASS_NAME, FLOATING_MENU_WIDTH_CLASS_NAME, MENU_ITEM_CLASS_NAME } from "./menuClassNames.ts"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { stopRowClick, stopRowKeyDown } from "./stopRowClick.ts"
import { Button } from "./Button.tsx"
import { useCloseOnEscape } from "../hooks/useCloseOnEscape.ts"

const optionsMenuWidthPx = 208 // Matches `FLOATING_MENU_WIDTH_CLASS_NAME`.
const optionsMenuGapPx = 8
const viewportEdgeMarginPx = 8

// Where a floating menu sits on screen, measured from the viewport's top-left.
type FloatingMenuPosition = {
  topPx: number
  leftPx: number
}

// Where the menu is drawn.
// - "below-button": absolutely positioned under the button, for list rows whose
//   parents do not clip it.
// - "floating": drawn on `document.body` at a fixed spot under the button, for
//   the left nav and the cards, whose parents would clip an absolute menu.
export type OptionsMenuPlacement = "below-button" | "floating"

// One choice in the menu. A destructive item, such as Delete, is drawn in the
// error color so it stands apart. A menu that picks one value among several sets
// `isSelected` on every item, and the chosen one shows a check mark. A disabled
// item cannot be chosen, and `disabledReason` says why in its hover text.
export type OptionsMenuItem = {
  label: string
  iconName: string
  isDestructive?: boolean
  isSelected?: boolean
  isDisabled?: boolean
  disabledReason?: string
  onSelect: () => void
}

// Closes the open menu on Escape and marks the key press as handled. The press
// still travels up to the document, where a dialog around the menu listens for
// Escape too (`useCloseOnEscape`). Marked as handled, it closes only the menu,
// and the next Escape closes the dialog.
function closeOnEscapeBeforeTheDocumentSeesIt(
  keyEvent: { key: string; preventDefault: () => void },
  onClose: () => void,
) {
  if (keyEvent.key !== "Escape") {
    return
  }
  keyEvent.preventDefault()
  onClose()
}

type OptionsMenuProps = {
  menuRef: React.RefObject<HTMLDivElement | null>
  floatingPosition?: FloatingMenuPosition
  menuItems: OptionsMenuItem[]
  // Names the menu for a screen reader.
  menuLabel: string
  onClose: () => void
}

// The "more options" menu. Plans and gear cards both show this one component,
// so the menu looks and behaves the same everywhere. Choosing an item closes it.
// The menu grows out of its button when it opens and fades when it closes; its
// parent keeps it mounted until the fade ends. While it fades, the menu ignores
// the pointer, so an item cannot be chosen a second time. For the keyboard,
// focus moves to the first item when the menu opens, the arrow keys, Home and End
// move between items, and focus goes back to the "more options" button as soon as
// the menu starts to close (`useFocusScope`).
function OptionsMenu({ menuRef, floatingPosition, menuItems, menuLabel, onClose }: OptionsMenuProps) {
  const popoverMotionProps = usePopoverMotionProps()
  const isPresent = useIsPresent()
  useFocusScope({ containerRef: menuRef, isActive: isPresent, shouldUseMenuKeys: true })
  const positionClassName = floatingPosition === undefined ? "absolute top-full right-0 mt-2" : "fixed"
  const pointerEvents = isPresent ? undefined : ("none" as const)
  const positionStyle =
    floatingPosition === undefined
      ? { pointerEvents }
      : { top: floatingPosition.topPx, left: floatingPosition.leftPx, zIndex: "var(--layer-menu)", pointerEvents }
  return (
    <motion.div
      {...popoverMotionProps}
      ref={menuRef}
      role="menu"
      aria-label={menuLabel}
      className={`${positionClassName} origin-top-right ${FLOATING_MENU_WIDTH_CLASS_NAME} ${FLOATING_MENU_CLASS_NAME}`}
      style={positionStyle}
      onClick={stopRowClick}
      onKeyDown={(keyEvent) => {
        closeOnEscapeBeforeTheDocumentSeesIt(keyEvent, onClose)
        stopRowKeyDown(keyEvent)
      }}
    >
      {menuItems.map((menuItem) => (
        <Button
          key={menuItem.label}
          type="button"
          role={menuItem.isSelected === undefined ? "menuitem" : "menuitemradio"}
          aria-checked={menuItem.isSelected}
          disabled={menuItem.isDisabled}
          title={menuItem.isDisabled === true ? menuItem.disabledReason : undefined}
          className={
            menuItem.isDestructive === true
              ? `${MENU_ITEM_CLASS_NAME} text-error hover:bg-error/15`
              : `${MENU_ITEM_CLASS_NAME} text-on-surface hover:bg-surface-container disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent`
          }
          onClick={() => {
            onClose()
            menuItem.onSelect()
          }}
        >
          <MaterialIcon
            size="md"
            name={menuItem.iconName}
            className={menuItem.isDestructive === true ? "text-error" : "text-outline"}
          />
          <span className="flex-1">{menuItem.label}</span>
          {menuItem.isSelected === true ? <MaterialIcon size="md" name="check" className="text-primary" /> : null}
        </Button>
      ))}
    </motion.div>
  )
}

type OptionsMenuButtonProps = {
  isOpen: boolean
  placement?: OptionsMenuPlacement
  menuItems: OptionsMenuItem[]
  // Names the menu for a screen reader. The default says what every one of these
  // menus is; a caller whose menu belongs to a named thing can say which.
  menuLabel?: string
  onToggle: () => void
  onClose: () => void
}

// The ellipsis button and the menu it opens. The menu closes on Escape or on a
// click anywhere outside the button and the menu. An Escape pressed in the menu
// or on its open button closes only the menu, even inside a dialog. Whoever renders this owns
// `isOpen`, so only one menu is open at a time.
export function OptionsMenuButton({
  isOpen,
  placement = "below-button",
  menuItems,
  menuLabel = "More options",
  onToggle,
  onClose,
}: OptionsMenuButtonProps) {
  const wrapperRef = useRef<HTMLSpanElement>(null)
  const menuRef = useRef<HTMLDivElement>(null)
  const [floatingPosition, setFloatingPosition] = useState<FloatingMenuPosition | null>(null)

  useLayoutEffect(() => {
    if (!isOpen || placement !== "floating" || wrapperRef.current === null) {
      return
    }
    const buttonBounds = wrapperRef.current.getBoundingClientRect()
    const rightAlignedLeftPx = buttonBounds.right - optionsMenuWidthPx
    setFloatingPosition({
      topPx: buttonBounds.bottom + optionsMenuGapPx,
      leftPx: Math.max(viewportEdgeMarginPx, rightAlignedLeftPx),
    })
  }, [isOpen, placement])

  useCloseOnEscape({ isActive: isOpen, onClose })

  useEffect(() => {
    if (!isOpen) {
      return
    }
    // A floating menu does not move with its button, so scrolling closes it.
    if (placement === "floating") {
      document.addEventListener("scroll", onClose, true)
    }
    return () => {
      document.removeEventListener("scroll", onClose, true)
    }
  }, [isOpen, placement, onClose])

  useCloseOnOutsidePointerDown({
    isActive: isOpen,
    containerRefs: [wrapperRef, menuRef],
    onPointerDownOutside: onClose,
  })

  // A floating menu waits for its button's position before it is drawn.
  const isMenuShown = isOpen && (placement !== "floating" || floatingPosition !== null)
  const menu = (
    <OptionsMenu
      key="options-menu"
      menuRef={menuRef}
      floatingPosition={placement === "floating" ? (floatingPosition ?? undefined) : undefined}
      menuItems={menuItems}
      menuLabel={menuLabel}
      onClose={onClose}
    />
  )
  // `AnimatePresence` ignores a portal that is its direct child, so a floating
  // menu is drawn by putting `AnimatePresence` inside the portal, not around it.
  const presentMenu = <AnimatePresence>{isMenuShown ? menu : null}</AnimatePresence>

  return (
    <span ref={wrapperRef} className="relative">
      <HoverTooltip label="More options">
        <Button
          type="button"
          aria-label="More options"
          aria-expanded={isOpen}
          aria-haspopup="menu"
          className={
            isOpen
              ? "flex cursor-pointer items-center justify-center rounded-shape-sm bg-surface-container p-2 text-primary shadow-raised"
              : "flex cursor-pointer items-center justify-center rounded-shape-sm p-2 text-outline transition-colors hover:bg-surface-container hover:text-on-surface"
          }
          onClick={(clickEvent) => {
            stopRowClick(clickEvent)
            onToggle()
          }}
          onKeyDown={(keyEvent) => {
            if (isOpen) {
              closeOnEscapeBeforeTheDocumentSeesIt(keyEvent, onClose)
            }
            stopRowKeyDown(keyEvent)
          }}
        >
          <MaterialIcon size="md" name="more_vert" />
        </Button>
      </HoverTooltip>
      {placement === "floating" ? createPortal(presentMenu, document.body) : presentMenu}
    </span>
  )
}
