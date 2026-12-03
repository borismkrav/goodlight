import { useState } from "react"
import { PRIMARY_BUTTON_CLASS_NAME, SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { Button } from "../../Button.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { OptionsMenuButton } from "../../OptionsMenuButton.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"

type TimelineEntryPopoverHeaderProps = {
  editedBlockName: string
  // The kind of the block as the chart labels it, such as "Shot".
  kindLabel: string
  // "Unschedule" for a shot or a setup, "Remove" for an activity.
  unscheduleLabel: string
  // Null when the block cannot be unscheduled on its own (a shot of a scheduled
  // setup), which leaves out the options menu.
  onUnschedule: (() => void) | null
  onClose: () => void
}

// The top row of the block popover: the block's name with its kind under it, an
// options menu that holds Unschedule or Remove, and a close button. The menu is
// drawn inside the popover, not in the page body, so a press on a menu row
// counts as a press inside the popover and does not close it before the row's
// click happens.
export function TimelineEntryPopoverHeader({
  editedBlockName,
  kindLabel,
  unscheduleLabel,
  onUnschedule,
  onClose,
}: TimelineEntryPopoverHeaderProps) {
  const [isOptionsMenuOpen, setIsOptionsMenuOpen] = useState(false)
  return (
    <div className="flex items-start justify-between gap-2">
      <div className="flex min-w-0 flex-col">
        <h3 className="min-w-0">
          <TruncatedText as="div" text={editedBlockName} className="text-title-md font-semibold text-on-surface" />
        </h3>
        <span className="eyebrow-label">{kindLabel}</span>
      </div>
      <div className="-mr-2 -mt-1 flex shrink-0 items-center">
        {onUnschedule === null ? null : (
          <OptionsMenuButton
            isOpen={isOptionsMenuOpen}
            menuItems={[{ label: unscheduleLabel, iconName: "event_busy", isDestructive: true, onSelect: onUnschedule }]}
            onToggle={() => setIsOptionsMenuOpen(!isOptionsMenuOpen)}
            onClose={() => setIsOptionsMenuOpen(false)}
          />
        )}
        <Button
          type="button"
          aria-label="Close"
          className="flex cursor-pointer items-center justify-center rounded-shape-sm p-2 text-outline transition-colors hover:bg-surface-container hover:text-on-surface"
          onClick={onClose}
        >
          <MaterialIcon size="md" name="close" />
        </Button>
      </div>
    </div>
  )
}

type TimelineEntryFormActionsProps = {
  isInPopover: boolean
  // True when the form adds a new activity, so there is no block to unschedule.
  isAdding: boolean
  canSubmit: boolean
  unscheduleLabel: string
  // Null when the block cannot be unscheduled on its own, which leaves out the button.
  onUnschedule: (() => void) | null
  onCancel: () => void
}

// The row of buttons at the bottom of the block form. In the popover it is
// Cancel on the left and Save on the right, because Unschedule is in the
// header's options menu. In the card under the chart it is Save, Cancel, and an
// Unschedule button at the far end; a new activity has no Unschedule.
export function TimelineEntryFormActions({
  isInPopover,
  isAdding,
  canSubmit,
  unscheduleLabel,
  onUnschedule,
  onCancel,
}: TimelineEntryFormActionsProps) {
  if (isInPopover) {
    return (
      <div className="flex items-center justify-between gap-3 border-t border-surface-container-high/60 pt-4">
        <Button type="button" className={SECONDARY_BUTTON_CLASS_NAME} onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" disabled={!canSubmit} className={PRIMARY_BUTTON_CLASS_NAME}>
          Save
        </Button>
      </div>
    )
  }
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Button type="submit" disabled={!canSubmit} className={PRIMARY_BUTTON_CLASS_NAME}>
        {isAdding ? "Add activity" : "Save block"}
      </Button>
      <Button type="button" className={SECONDARY_BUTTON_CLASS_NAME} onClick={onCancel}>
        Cancel
      </Button>
      {isAdding || onUnschedule === null ? null : (
        <Button type="button" className={`${SECONDARY_BUTTON_CLASS_NAME} ml-auto`} onClick={onUnschedule}>
          <MaterialIcon size="md" name="event_busy" />
          {unscheduleLabel}
        </Button>
      )}
    </div>
  )
}
