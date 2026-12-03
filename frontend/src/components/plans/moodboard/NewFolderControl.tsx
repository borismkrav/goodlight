import { AnimatePresence, motion } from "motion/react"
import { useRef, useState } from "react"
import { useCloseOnOutsidePointerDown } from "../../../hooks/useCloseOnOutsidePointerDown.ts"
import { useFocusScope } from "../../../hooks/useFocusScope.ts"
import { usePopoverMotionProps } from "../../../hooks/useOverlayMotion.ts"
import { SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { Button } from "../../Button.tsx"
import { HoverTooltip } from "../../HoverTooltip.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { LABEL_HIDDEN_ON_NARROW_PAGE_CLASS_NAME } from "./moodboardToolbarClassNames.ts"
import { NewFolderNameForm } from "./NewFolderNameForm.tsx"

// Where the name form is drawn once "New folder" is pressed.
// - "panel-under-button-start": in a floating panel under the button, with the
//   panel's left edge on the button's left edge. For a button on the left of a row.
// - "panel-under-button-end": the same panel with its right edge on the button's
//   right edge. For a button on the right of a row, so the panel stays on the page.
// - "in-place-of-button": the form takes the button's place. For a column with
//   nothing beside the button, such as the picture details dialog, whose scroll
//   area would hide a floating panel.
export type NewFolderFormPlacement = "panel-under-button-start" | "panel-under-button-end" | "in-place-of-button"

type NewFolderControlProps = {
  // The names of the board's folders, so the field can refuse a name already in use.
  existingFolderNames: string[]
  formPlacement: NewFolderFormPlacement
  // A sentence above the name field of the panel, such as what happens to the
  // selected pictures. Left out when the button's label says it all.
  panelHint?: string
  isDisabled?: boolean
  // Shown while the pointer is over the button: what the new folder is for.
  buttonTooltip: string
  // True in a crowded row: while the page is under 840px wide the button shows
  // only its icon, and the tooltip and the screen reader name say the rest.
  isLabelHiddenOnNarrowPage?: boolean
  // True to start with the name form open, when the picture's right-click menu
  // asked for a new folder.
  isFormOpenAtStart?: boolean
  // Resolves to the error sentence to show in the form, or null when the folder was created.
  onCreate: (folderName: string) => Promise<string | null>
}

// The "New folder" button of the mood board and the name form it opens
// (`NewFolderNameForm`).
//
// In a toolbar row the form opens in a floating panel under the button. The
// button stays where it is and nothing beside it moves, because a form that
// took the button's place was wider than the button and pushed the other
// buttons of the row sideways, and onto a second line on a narrow page. A press
// outside the button and the panel, or Escape, closes the panel, and focus goes
// back to the button (`useFocusScope`). The panel fades in from the button and
// fades out.
//
// In the picture details dialog the form takes the button's place instead,
// which `formPlacement` chooses.
export function NewFolderControl({
  existingFolderNames,
  formPlacement,
  panelHint,
  isDisabled = false,
  buttonTooltip,
  isLabelHiddenOnNarrowPage = false,
  isFormOpenAtStart = false,
  onCreate,
}: NewFolderControlProps) {
  const [isFormOpen, setIsFormOpen] = useState(isFormOpenAtStart)
  const wrapperRef = useRef<HTMLDivElement>(null)
  const panelRef = useRef<HTMLDivElement>(null)
  const popoverMotionProps = usePopoverMotionProps()
  const isFormInPanel = formPlacement !== "in-place-of-button"
  const isPanelOpen = isFormInPanel && isFormOpen

  function closeForm() {
    setIsFormOpen(false)
  }

  useCloseOnOutsidePointerDown({
    isActive: isPanelOpen,
    containerRefs: [wrapperRef],
    onPointerDownOutside: closeForm,
  })
  // The panel is a dialog (its button says so): focus goes back to the
  // "New folder" button when it closes.
  useFocusScope({ containerRef: panelRef, isActive: isPanelOpen })

  const nameForm = <NewFolderNameForm existingFolderNames={existingFolderNames} onCreate={onCreate} onClose={closeForm} />

  if (!isFormInPanel && isFormOpen) {
    return nameForm
  }

  const panelSideClassName =
    formPlacement === "panel-under-button-end" ? "right-0 origin-top-right" : "left-0 origin-top-left"

  return (
    <div
      ref={wrapperRef}
      className="relative shrink-0"
      onKeyDown={(keyEvent) => {
        if (isPanelOpen && keyEvent.key === "Escape") {
          // Escape pressed on the button while its panel is open closes only
          // the panel, and does not also turn select mode off.
          keyEvent.stopPropagation()
          closeForm()
        }
      }}
    >
      {/* The tooltip is off while the panel is open, because it would cover the panel. */}
      <HoverTooltip label={buttonTooltip} isDisabled={isFormOpen}>
        <Button
          type="button"
          aria-label="New folder"
          aria-haspopup={isFormInPanel ? "dialog" : undefined}
          aria-expanded={isFormInPanel ? isPanelOpen : undefined}
          disabled={isDisabled}
          className={SECONDARY_BUTTON_CLASS_NAME}
          onClick={() => setIsFormOpen(!isFormOpen)}
        >
          <MaterialIcon size="md" name="create_new_folder" />
          <span className={isLabelHiddenOnNarrowPage ? LABEL_HIDDEN_ON_NARROW_PAGE_CLASS_NAME : ""}>New folder</span>
        </Button>
      </HoverTooltip>
      <AnimatePresence>
        {isPanelOpen ? (
          <motion.div
            {...popoverMotionProps}
            key="new-folder-panel"
            ref={panelRef}
            role="dialog"
            aria-label="New folder"
            className={`absolute top-full layer-menu mt-2 flex w-80 flex-col gap-3 rounded-shape-md border border-surface-container-high/60 bg-surface-container-high p-4 shadow-floating backdrop-blur-xl ${panelSideClassName}`}
          >
            {panelHint === undefined ? null : <p className="text-body-md text-on-surface-variant">{panelHint}</p>}
            {nameForm}
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  )
}
