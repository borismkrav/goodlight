import { OptionsMenuButton } from "../OptionsMenuButton.tsx"
import { participantMenuItemsOf, type ParticipantMenuControls } from "./participantMenu.ts"

type ParticipantOptionsMenuProps = {
  isArchived: boolean
  menuControls: ParticipantMenuControls
}

// The ellipsis menu of a contact on its card, its row, and its details dialog.
// It is dimmed and ignores presses while a change to the contact is running, so
// a second Archive or Delete cannot start before the first one ends.
export function ParticipantOptionsMenu({ isArchived, menuControls }: ParticipantOptionsMenuProps) {
  return (
    <div className={`shrink-0 ${menuControls.isChangePending ? "pointer-events-none opacity-50" : ""}`}>
      <OptionsMenuButton
        isOpen={menuControls.isMenuOpen}
        placement="floating"
        menuItems={participantMenuItemsOf(isArchived, menuControls)}
        onToggle={menuControls.onToggleMenu}
        onClose={menuControls.onCloseMenu}
      />
    </div>
  )
}
