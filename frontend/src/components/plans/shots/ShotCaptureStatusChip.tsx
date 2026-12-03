import { useRef, useState } from "react"
import type { ShotCaptureStatus } from "../../../api/shotTypes.ts"
import { useCloseOnOutsidePointerDown } from "../../../hooks/useCloseOnOutsidePointerDown.ts"
import { useFocusScope } from "../../../hooks/useFocusScope.ts"
import { Button } from "../../Button.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import {
  captureStatusChipClassNames,
  captureStatusesInOrder,
  captureStatusIconNames,
  captureStatusLabels,
} from "./shotLabels.ts"
import { useCloseOnEscape } from "../../../hooks/useCloseOnEscape.ts"

type ShotCaptureStatusChipProps = {
  shotTitle: string
  captureStatus: ShotCaptureStatus
  onChange: (captureStatus: ShotCaptureStatus) => void
}

// The status pill on a shot card: Planned, Captured, or Skipped. It
// is a button, and pressing it opens a small menu of the three statuses, so the
// person can mark a shot on the shoot day without opening the edit form. The
// menu closes when a status is picked, on Escape, and on a press outside it. For
// the keyboard, focus moves to the first status when the menu opens, the arrow
// keys move between the three, and focus goes back to the pill when it closes.
export function ShotCaptureStatusChip({ shotTitle, captureStatus, onChange }: ShotCaptureStatusChipProps) {
  const [isMenuOpen, setIsMenuOpen] = useState(false)
  const chipRootRef = useRef<HTMLDivElement>(null)
  const menuRef = useRef<HTMLDivElement>(null)

  useCloseOnEscape({ isActive: isMenuOpen, onClose: () => setIsMenuOpen(false) })
  useCloseOnOutsidePointerDown({
    isActive: isMenuOpen,
    containerRefs: [chipRootRef],
    onPointerDownOutside: () => setIsMenuOpen(false),
  })
  useFocusScope({ containerRef: menuRef, isActive: isMenuOpen, shouldUseMenuKeys: true })

  return (
    <div ref={chipRootRef} className="relative">
      <Button
        type="button"
        aria-haspopup="menu"
        aria-expanded={isMenuOpen}
        aria-label={`${shotTitle}: ${captureStatusLabels[captureStatus]}. Change the status`}
        className={`inline-flex cursor-pointer items-center gap-1 rounded-full px-2 py-1 text-label-md transition-colors ${captureStatusChipClassNames[captureStatus]}`}
        onClick={() => setIsMenuOpen(!isMenuOpen)}
      >
        <MaterialIcon size="xs" name={captureStatusIconNames[captureStatus]} />
        {captureStatusLabels[captureStatus]}
        <MaterialIcon
          size="xs"
          name="expand_more"
          className={`transition-transform duration-medium ${isMenuOpen ? "rotate-180" : ""}`}
        />
      </Button>
      {isMenuOpen ? (
        <div
          ref={menuRef}
          role="menu"
          aria-label="Shot status"
          className="absolute top-full left-0 layer-menu mt-2 flex w-44 flex-col rounded-shape-md border border-surface-container-high/60 bg-surface-container-high py-2 shadow-floating backdrop-blur-xl"
        >
          {captureStatusesInOrder.map((menuStatus) => (
            <Button
              key={menuStatus}
              type="button"
              role="menuitemradio"
              aria-checked={menuStatus === captureStatus}
              className={`flex w-full cursor-pointer items-center gap-3 px-4 py-2 text-left text-body-md transition-colors hover:bg-surface-container ${
                menuStatus === captureStatus ? "text-primary" : "text-on-surface"
              }`}
              onClick={() => {
                setIsMenuOpen(false)
                if (menuStatus !== captureStatus) {
                  onChange(menuStatus)
                }
              }}
            >
              <MaterialIcon size="md" name={captureStatusIconNames[menuStatus]} />
              {captureStatusLabels[menuStatus]}
            </Button>
          ))}
        </div>
      ) : null}
    </div>
  )
}
