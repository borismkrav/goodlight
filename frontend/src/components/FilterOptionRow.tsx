import type { ReactNode } from "react"
import { Button } from "./Button.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"

const FILTER_ROW_CLASS_NAME =
  "flex w-full cursor-pointer items-center justify-between gap-2 px-4 py-2 text-left text-label-md text-on-surface hover:bg-surface-container-high"

// One checkable row of a Filters menu: a check box, the label, and how many
// items it covers. Any number of these can be checked at once.
export function FilterOptionRow({
  isChecked,
  count,
  onToggle,
  children,
}: {
  isChecked: boolean
  count: number
  onToggle: () => void
  children: ReactNode
}) {
  return (
    <Button
      type="button"
      role="menuitemcheckbox"
      aria-checked={isChecked}
      className={FILTER_ROW_CLASS_NAME}
      onClick={onToggle}
    >
      <span className="flex min-w-0 items-center gap-2">
        <MaterialIcon
          size="md"
          name={isChecked ? "check_box" : "check_box_outline_blank"}
          className={isChecked ? "text-primary" : "text-outline"}
        />
        {children}
      </span>
      <span className="text-label-md text-outline">{count}</span>
    </Button>
  )
}

// One row of a Filters menu's "Sort by" section: a radio button and the label.
// Exactly one row of the section is selected, and picking another moves the
// selection, which is what a radio button does and a check box does not.
export function SortOptionRow({
  isSelected,
  onSelect,
  children,
}: {
  isSelected: boolean
  onSelect: () => void
  children: ReactNode
}) {
  return (
    <Button
      type="button"
      role="menuitemradio"
      aria-checked={isSelected}
      className={FILTER_ROW_CLASS_NAME}
      onClick={onSelect}
    >
      <span className="flex min-w-0 items-center gap-2">
        <MaterialIcon
          size="md"
          name={isSelected ? "radio_button_checked" : "radio_button_unchecked"}
          className={isSelected ? "text-primary" : "text-outline"}
        />
        {children}
      </span>
    </Button>
  )
}
