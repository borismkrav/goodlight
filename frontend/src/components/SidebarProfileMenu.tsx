import { useRef } from "react"
import { useLocation, useNavigate } from "react-router-dom"
import { useCloseOnOutsidePointerDown } from "../hooks/useCloseOnOutsidePointerDown.ts"
import { useFocusScope } from "../hooks/useFocusScope.ts"
import { clearSelectedPersonId } from "../selectedPerson.ts"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { PersonAvatar } from "./profiles/PersonAvatar.tsx"
import { fullNameOf, profileSummaryOf } from "./profiles/profileLabels.ts"
import { useSelectedPerson } from "../contexts/selectedPersonContext.ts"
import type { SettingsNavigationState } from "../pages/settings/settingsNavigation.ts"
import { Button } from "./Button.tsx"
import { TruncatedText } from "./TruncatedText.tsx"
import { useCloseOnEscape } from "../hooks/useCloseOnEscape.ts"

type SidebarProfileMenuProps = {
  isSidebarCollapsed: boolean
  isMenuOpen: boolean
  onMenuOpenChange: (isMenuOpen: boolean) => void
}

// The bottom block of the sidebar. It shows the selected person (read from
// `SelectedPersonContext`) as a round avatar with the name and the skill/genre line, the same way the
// profile picker on the home page shows them. Clicking the block opens a menu
// with "Settings", which opens `/settings/personal` and passes the current
// page so "Back to App" can return to it, and "Log out", which clears the
// stored person id and returns to `/` so a profile can be picked or created.
// The sidebar owns `isMenuOpen`: it keeps the sidebar open while the menu is
// open, and the sidebar mounts a new copy of this block each time it opens or
// closes, so state kept in here would be lost.
export function SidebarProfileMenu({
  isSidebarCollapsed,
  isMenuOpen,
  onMenuOpenChange,
}: SidebarProfileMenuProps) {
  const navigate = useNavigate()
  const location = useLocation()
  const containerRef = useRef<HTMLDivElement>(null)
  const person = useSelectedPerson()

  useCloseOnEscape({ isActive: isMenuOpen, onClose: () => onMenuOpenChange(false) })
  // Focus moves to the first item when the menu opens, the arrow keys move
  // between items, and focus goes back to the profile button when it closes.
  const menuRef = useRef<HTMLDivElement>(null)
  useFocusScope({ containerRef: menuRef, isActive: isMenuOpen, shouldUseMenuKeys: true })
  useCloseOnOutsidePointerDown({
    isActive: isMenuOpen,
    containerRefs: [containerRef],
    onPointerDownOutside: () => onMenuOpenChange(false),
  })

  function openSettings() {
    onMenuOpenChange(false)
    const settingsNavigationState: SettingsNavigationState = {
      returnPath: `${location.pathname}${location.search}`,
    }
    navigate("/settings/personal", { state: settingsNavigationState })
  }

  function logOut() {
    clearSelectedPersonId()
    navigate("/")
  }

  const profileSummary = profileSummaryOf(person)
  const profileName = fullNameOf(person)

  return (
    <div ref={containerRef} className="relative shrink-0 border-t border-surface-container-high pt-4">
      {isMenuOpen ? (
        <div
          ref={menuRef}
          role="menu"
          aria-label="Profile menu"
          className="absolute right-0 bottom-full left-0 mb-2 overflow-hidden rounded-shape-sm border border-surface-container-high bg-surface-container p-1 shadow-floating"
        >
          <Button
            type="button"
            role="menuitem"
            className="flex w-full cursor-pointer items-center gap-2 rounded-shape-sm px-3 py-2 text-left text-body-md text-on-surface-variant transition-colors hover:bg-surface-container-high hover:text-on-surface"
            onClick={openSettings}
          >
            <MaterialIcon size="md" name="settings" />
            <span>Settings</span>
          </Button>
          <Button
            type="button"
            role="menuitem"
            className="flex w-full cursor-pointer items-center gap-2 rounded-shape-sm px-3 py-2 text-left text-body-md text-on-surface-variant transition-colors hover:bg-surface-container-high hover:text-on-surface"
            onClick={logOut}
          >
            <MaterialIcon size="md" name="logout" />
            <span>Log out</span>
          </Button>
        </div>
      ) : null}
      <Button
        type="button"
        aria-haspopup="menu"
        aria-expanded={isMenuOpen}
        aria-label={`Profile menu for ${profileName}`}
        className={`flex w-full cursor-pointer items-center rounded-shape-sm p-2 text-left transition-colors hover:bg-surface-container ${isSidebarCollapsed ? "justify-center" : "gap-3"}`}
        onClick={() => onMenuOpenChange(!isMenuOpen)}
      >
        <PersonAvatar person={person} />
        {isSidebarCollapsed ? null : (
          <span className="min-w-0">
            <TruncatedText text={profileName} tooltipPlacement="right" className="block text-label-md text-on-surface" />
            {profileSummary === "" ? null : (
              <TruncatedText
                text={profileSummary}
                tooltipPlacement="right"
                className="block text-body-sm text-on-surface-variant"
              />
            )}
          </span>
        )}
      </Button>
    </div>
  )
}
