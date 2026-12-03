import type { ReactNode } from "react"
import { PRIMARY_BUTTON_CLASS_NAME, SECONDARY_BUTTON_CLASS_NAME } from "../../pages/settings/settingsButtonClassNames.ts"
import { Button } from "../Button.tsx"
import { HoverTooltip } from "../HoverTooltip.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"

// The pieces the Kit, Shots, Day, and Moodboard tabs share, so a card, an icon
// button, or an empty message looks the same on every tab.

type PlanItemCardProps = {
  // A suggestion from Claude is drawn dashed and amber, so it reads as "waiting
  // for you" and is not mistaken for an item that is already planned.
  isSuggestion: boolean
  // Layout classes of the card's own content, such as `flex items-center gap-4 p-3`.
  className: string
  children: ReactNode
}

export function PlanItemCard({ isSuggestion, className, children }: PlanItemCardProps) {
  const stateClassName = isSuggestion
    ? "border-dashed border-primary-container/40 bg-primary-container/5"
    : "border-surface-container-high/60 bg-surface-container-low"
  return <div className={`rounded-shape-md border shadow-raised ${stateClassName} ${className}`}>{children}</div>
}

type RowIconButtonProps = {
  // The tooltip, such as "Remove from the kit list".
  label: string
  // What a screen reader says. It names the item, because a list of cards would
  // otherwise read the same label many times.
  ariaLabel: string
  iconName: string
  isDisabled?: boolean
  onPress: () => void
}

// A small icon button at the end of a card, such as Edit or Remove. It has no
// text, so the tooltip says what it does.
export function RowIconButton({ label, ariaLabel, iconName, isDisabled = false, onPress }: RowIconButtonProps) {
  return (
    <HoverTooltip label={label}>
      <Button
        type="button"
        aria-label={ariaLabel}
        disabled={isDisabled}
        className="inline-flex shrink-0 cursor-pointer items-center rounded-shape-sm p-2 text-outline transition-colors hover:bg-surface-container hover:text-on-surface disabled:cursor-not-allowed disabled:opacity-30 disabled:hover:bg-transparent disabled:hover:text-outline"
        onClick={onPress}
      >
        <MaterialIcon size="md" name={iconName} />
      </Button>
    </HoverTooltip>
  )
}

// The classes of the box that holds a name and its `NameActionButton`s. The box
// is only as wide as the name and its buttons, so they sit right after the last
// letter, and they show while the pointer is over the name or one of them.
export const NAME_WITH_ACTIONS_CLASS_NAME = "group/name flex min-w-0 items-center gap-1"

type NameActionButtonProps = {
  // The tooltip, such as "Edit this setup".
  label: string
  // What a screen reader says. It names the item, because a list of headings
  // would otherwise read the same label many times.
  ariaLabel: string
  // The Material icon, such as "edit" or "delete".
  iconName: string
  onPress: () => void
}

// A small icon button right after a name, such as the pencil and the bin of a
// setup heading. It is hidden until the pointer is over the name, the keyboard
// focus is inside the box, or the screen is a touch screen, which has no
// hover. It must be inside a box with `NAME_WITH_ACTIONS_CLASS_NAME`.
export function NameActionButton({ label, ariaLabel, iconName, onPress }: NameActionButtonProps) {
  return (
    <HoverTooltip label={label}>
      <Button
        type="button"
        aria-label={ariaLabel}
        className="shrink-0 cursor-pointer rounded-shape-xs p-1 text-outline opacity-0 transition-opacity group-focus-within/name:opacity-100 group-hover/name:opacity-100 pointer-coarse:opacity-100 hover:text-on-surface"
        onClick={onPress}
      >
        <MaterialIcon size="sm" name={iconName} />
      </Button>
    </HoverTooltip>
  )
}

// The two buttons on a suggestion from Claude.
export function SuggestionButtons({ onAccept, onDismiss }: { onAccept: () => void; onDismiss: () => void }) {
  return (
    <>
      <Button type="button" className={PRIMARY_BUTTON_CLASS_NAME} onClick={onAccept}>
        <MaterialIcon size="md" name="check" />
        Accept
      </Button>
      <Button type="button" className={SECONDARY_BUTTON_CLASS_NAME} onClick={onDismiss}>
        Dismiss
      </Button>
    </>
  )
}

// The "Add ..." button in a tab's header, which opens the tab's add form.
export function AddItemButton({ label, onPress }: { label: string; onPress: () => void }) {
  return (
    <Button type="button" className={SECONDARY_BUTTON_CLASS_NAME} onClick={onPress}>
      <MaterialIcon size="md" name="add" className="text-primary" />
      {label}
    </Button>
  )
}

// The dashed box a tab shows in place of an empty list.
export function EmptyListMessage({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-shape-md border border-dashed border-surface-container-high px-6 py-10 text-center text-body-lg text-on-surface-variant">
      {children}
    </p>
  )
}
