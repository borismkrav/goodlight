import type { OptionsMenuItem } from "../OptionsMenuButton.tsx"

// What a contact's card or row needs from the Contacts page for its "more
// options" menu: whether the menu is open, whether a change to the contact is
// running, and the three things the menu can do.
export type ParticipantMenuControls = {
  isMenuOpen: boolean
  isChangePending: boolean
  onToggleMenu: () => void
  onCloseMenu: () => void
  onEdit: () => void
  onSetArchived: (isArchived: boolean) => void
  onDelete: () => void
}

// Edit, then Archive or Unarchive, then Delete. Delete is drawn in the error
// color, because it also removes the person from every plan.
export function participantMenuItemsOf(isArchived: boolean, menuControls: ParticipantMenuControls): OptionsMenuItem[] {
  const archiveMenuItem: OptionsMenuItem = isArchived
    ? { label: "Unarchive", iconName: "unarchive", onSelect: () => menuControls.onSetArchived(false) }
    : { label: "Archive", iconName: "archive", onSelect: () => menuControls.onSetArchived(true) }
  return [
    { label: "Edit", iconName: "edit", onSelect: menuControls.onEdit },
    archiveMenuItem,
    { label: "Delete", iconName: "delete", isDestructive: true, onSelect: menuControls.onDelete },
  ]
}

// "On 1 plan", "On 3 plans", or "Not on any plans".
export function planCountLabelOf(planCount: number): string {
  if (planCount === 0) {
    return "Not on any plans"
  }
  return planCount === 1 ? "On 1 plan" : `On ${planCount} plans`
}
