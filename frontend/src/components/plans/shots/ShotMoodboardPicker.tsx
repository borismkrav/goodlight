import { useState, type RefObject } from "react"
import { createPortal } from "react-dom"
import { errorText } from "../../../api/apiClient.ts"
import { downloadReferenceImageFile, listPlanReferences, listReferenceFolders } from "../../../api/planReferenceClient.ts"
import type { PlanReference } from "../../../api/planReferenceTypes.ts"
import { buildBoardGroups } from "../../../moodboard/moodboardBoard.ts"
import { useAnchoredPopoverStyle } from "../../../hooks/useAnchoredPopoverStyle.ts"
import { useLoadedPlanContent } from "../../../planContentChanges.ts"
import { Button } from "../../Button.tsx"
import { ErrorMessage } from "../../ErrorMessage.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"

const REFERENCE_LOAD_FAILURE_MESSAGE = "The mood board could not be loaded."
const FOLDER_LOAD_FAILURE_MESSAGE = "The mood board folders could not be loaded."

// The popover is 24rem wide (`w-96`) and grows to at most 32rem tall. It is
// shorter only when the window leaves less room on the side it opens to.
const POPOVER_WIDTH_PX = 384
const POPOVER_PREFERRED_HEIGHT_PX = 512

type ShotMoodboardPickerProps = {
  planId: string
  // The picture the popover opens from, which it stays next to while the page scrolls.
  anchorRef: RefObject<HTMLElement | null>
  // Filled with the popover's element. The popover is drawn in `document.body`, so
  // the shot's picture box needs it to tell a press inside the popover from one outside.
  popoverRef: RefObject<HTMLDivElement | null>
  // Resolves to true when the picture was set on the shot. The picker closes
  // itself through `onClose` only after that, so a failure stays readable here.
  onPickPicture: (pickedFile: File) => Promise<boolean>
  onClose: () => void
}

// The popover that opens next to a shot's picture when the person chooses
// "From moodboard". It is drawn in `document.body` at a fixed spot, under the
// picture or above it, whichever has room (`useAnchoredPopoverStyle`), and follows
// the picture while the page scrolls or the window resizes. It shows every mood board picture as a thumbnail, under the
// name of its folder, in the order of the Moodboard tab (`buildBoardGroups`).
// Pressing a thumbnail downloads that picture and sets it as the shot's
// reference image through the same upload as a picked file, so the size and type
// checks are the same. The picker loads the board itself: the Shots tab does not
// otherwise need the mood board, and it must not hold it while the picker is
// closed. A failed download or upload shows its sentence in the picker.
export function ShotMoodboardPicker({ planId, anchorRef, popoverRef, onPickPicture, onClose }: ShotMoodboardPickerProps) {
  const { content: planReferences, loadErrorMessage: referenceLoadErrorMessage } = useLoadedPlanContent(
    planId,
    "references",
    listPlanReferences,
    REFERENCE_LOAD_FAILURE_MESSAGE,
  )
  const { content: folders, loadErrorMessage: folderLoadErrorMessage } = useLoadedPlanContent(
    planId,
    "references",
    listReferenceFolders,
    FOLDER_LOAD_FAILURE_MESSAGE,
  )
  const [pickedReferenceId, setPickedReferenceId] = useState<string | null>(null)
  const [pickErrorMessage, setPickErrorMessage] = useState<string | null>(null)
  const placementStyle = useAnchoredPopoverStyle({
    anchorRef,
    widthPx: POPOVER_WIDTH_PX,
    preferredHeightPx: POPOVER_PREFERRED_HEIGHT_PX,
  })

  async function pickReference(planReference: PlanReference) {
    if (pickedReferenceId !== null) {
      return
    }
    setPickedReferenceId(planReference.plan_reference_id)
    setPickErrorMessage(null)
    try {
      const referenceFile = await downloadReferenceImageFile(planReference)
      const wasSet = await onPickPicture(referenceFile)
      if (wasSet) {
        onClose()
        return
      }
      setPickErrorMessage("The picture could not be set.")
    } catch (error: unknown) {
      setPickErrorMessage(errorText(error, "The picture could not be loaded."))
    }
    setPickedReferenceId(null)
  }

  function renderBody() {
    const loadErrorMessage = referenceLoadErrorMessage ?? folderLoadErrorMessage
    if (loadErrorMessage !== null) {
      return <ErrorMessage message={loadErrorMessage} />
    }
    if (planReferences === null || folders === null) {
      return <p className="text-body-md text-on-surface-variant">Loading…</p>
    }
    const groupsWithPictures = buildBoardGroups(folders, planReferences).filter((group) => group.references.length > 0)
    if (groupsWithPictures.length === 0) {
      return <p className="text-body-md text-on-surface-variant">The mood board has no pictures yet.</p>
    }
    return groupsWithPictures.map((group) => {
      const groupName = group.folder === null ? "Unsorted" : group.folder.folder_name
      return (
        <section key={group.folder === null ? "unsorted" : group.folder.plan_reference_folder_id} className="flex flex-col gap-2">
          <TruncatedText text={groupName} className="text-label-md text-on-surface-variant" />
          <div className="grid grid-cols-4 gap-2">
            {group.references.map((planReference) => (
              <Button
                key={planReference.plan_reference_id}
                type="button"
                aria-label={planReference.caption === "" ? "Use this picture" : `Use the picture ${planReference.caption}`}
                disabled={pickedReferenceId !== null}
                className={`aspect-square cursor-pointer overflow-hidden rounded-shape-sm bg-surface-container-lowest transition-opacity duration-short ease-standard hover:opacity-80 disabled:cursor-wait ${
                  pickedReferenceId !== null && pickedReferenceId !== planReference.plan_reference_id ? "opacity-40" : ""
                }`}
                onClick={() => void pickReference(planReference)}
              >
                <img alt="" src={planReference.image_url} loading="lazy" className="h-full w-full object-cover" />
              </Button>
            ))}
          </div>
        </section>
      )
    })
  }

  return createPortal(
    <div
      ref={popoverRef}
      role="group"
      aria-label="Pick a picture from the mood board"
      style={placementStyle}
      className="fixed layer-menu flex w-96 max-w-[calc(100vw-1rem)] flex-col gap-4 overflow-y-auto rounded-shape-md border border-surface-container-high/60 bg-surface-container-high p-4 text-left shadow-floating backdrop-blur-xl"
    >
      {renderBody()}
      {pickErrorMessage === null ? null : <ErrorMessage message={pickErrorMessage} />}
    </div>,
    document.body,
  )
}
