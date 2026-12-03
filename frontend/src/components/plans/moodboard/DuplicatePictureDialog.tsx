import { motion } from "motion/react"
import { useEffect, useId, useState } from "react"
import type { PlanReference } from "../../../api/planReferenceTypes.ts"
import { useCloseOnEscape } from "../../../hooks/useCloseOnEscape.ts"
import { useBodyScrollLock } from "../../../hooks/useBodyScrollLock.ts"
import type { DuplicateChoice, DuplicatePrompt } from "../../../hooks/useMoodboardImport.ts"
import { useDialogPanelMotionProps } from "../../../hooks/useOverlayMotion.ts"
import { PRIMARY_BUTTON_CLASS_NAME, SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { Button } from "../../Button.tsx"
import { DialogBackdrop } from "../../DialogBackdrop.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"

type DuplicatePictureDialogProps = {
  duplicatePrompt: DuplicatePrompt
  // `shouldApplyToAll` is true when the person ticked the box, so the choice
  // answers every waiting duplicate and not only this one.
  onChoose: (choice: DuplicateChoice, shouldApplyToAll: boolean) => void
}

function describeFileSize(sizeBytes: number): string {
  const megabytes = sizeBytes / (1024 * 1024)
  if (megabytes >= 1) {
    return `${megabytes.toFixed(1)} MB`
  }
  return `${Math.max(1, Math.round(sizeBytes / 1024))} KB`
}

type ComparedPictureProps = {
  heading: string
  imageUrl: string
  details: string
}

// One of the two pictures being compared: a labelled thumbnail with a line of
// facts under it. The whole picture is shown (`object-contain`) and not
// cropped, because the person is judging which file is the better copy.
function ComparedPicture({ heading, imageUrl, details }: ComparedPictureProps) {
  return (
    <figure className="flex min-w-0 flex-col gap-2">
      <figcaption className="text-label-lg text-on-surface-variant">{heading}</figcaption>
      <div className="aspect-square overflow-hidden rounded-shape-md border border-surface-container-high bg-surface-container-lowest">
        <img alt={heading} src={imageUrl} className="size-full object-contain" />
      </div>
      <TruncatedText as="div" text={details} className="text-body-sm text-outline" />
    </figure>
  )
}

function describeExistingPicture(existingReference: PlanReference): string {
  return `${existingReference.image_width_px} × ${existingReference.image_height_px} px`
}

// The question the Moodboard tab asks when a picked file has the same name as a
// picture already on the board, in the way Apple Photos asks it: both pictures
// side by side, and a choice for the new file.
//
// - Replace: the picture on the board gets the new file's pixels and keeps its
//   caption, tags, folder, and place.
// - Keep both: the new file is added as another picture.
// - Skip: the new file is not added and the board stays as it is. Escape does this.
//
// When more than one question is waiting (a folder with many repeats), a box
// "Do this for all N duplicates" lets one choice answer them all, so the
// person does not repeat the flow for each file. The question is one dialog at
// a time: choosing shows the next waiting file in its place.
//
// The new file's thumbnail is a browser-made address of the local file. It is
// made when the dialog shows a file and freed when the dialog moves on.
export function DuplicatePictureDialog({ duplicatePrompt, onChoose }: DuplicatePictureDialogProps) {
  const { imageFile, existingReference, waitingCount } = duplicatePrompt
  const headingId = useId()
  const panelMotionProps = useDialogPanelMotionProps()
  const [shouldApplyToAll, setShouldApplyToAll] = useState(false)
  const [newFilePreviewUrl, setNewFilePreviewUrl] = useState<string | null>(null)
  useBodyScrollLock()
  useCloseOnEscape({ onClose: () => onChoose("skip", false) })

  useEffect(() => {
    const previewUrl = URL.createObjectURL(imageFile)
    setNewFilePreviewUrl(previewUrl)
    return () => {
      URL.revokeObjectURL(previewUrl)
    }
  }, [imageFile])

  const hasOtherDuplicates = waitingCount > 1
  const isApplyingToAll = hasOtherDuplicates && shouldApplyToAll
  const replaceLabel = isApplyingToAll ? `Replace all ${waitingCount}` : "Replace"

  function choose(choice: DuplicateChoice) {
    onChoose(choice, isApplyingToAll)
    setShouldApplyToAll(false)
  }

  return (
    <DialogBackdrop>
      <motion.div
        {...panelMotionProps}
        role="dialog"
        aria-modal="true"
        aria-labelledby={headingId}
        className="relative flex w-full max-w-xl flex-col gap-5 rounded-shape-lg border border-surface-container-high bg-surface-container p-6 shadow-overlay"
      >
        <div className="flex items-start gap-4">
          <div className="flex size-11 shrink-0 items-center justify-center rounded-shape-md bg-primary-container/15 text-primary">
            <MaterialIcon size="lg" name="content_copy" />
          </div>
          <div className="flex min-w-0 flex-1 flex-col gap-1 pt-1">
            <h2 id={headingId} className="text-headline-sm font-semibold tracking-tight text-on-surface">
              This picture is already on the board
            </h2>
            <p className="text-body-md text-on-surface-variant">
              A picture named <span className="font-medium text-on-surface">{imageFile.name}</span> is already on the
              mood board. Replacing it keeps its caption, tags, and folder.
            </p>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-4">
          <ComparedPicture
            heading="On the board"
            imageUrl={existingReference.image_url}
            details={describeExistingPicture(existingReference)}
          />
          {newFilePreviewUrl === null ? (
            <div />
          ) : (
            <ComparedPicture
              heading="New file"
              imageUrl={newFilePreviewUrl}
              details={describeFileSize(imageFile.size)}
            />
          )}
        </div>
        {hasOtherDuplicates ? (
          <label className="flex h-control-md cursor-pointer items-center gap-3 rounded-shape-sm px-3 transition-colors hover:bg-surface-container-high">
            <input
              type="checkbox"
              className="size-4 accent-primary-container"
              checked={shouldApplyToAll}
              onChange={(changeEvent) => setShouldApplyToAll(changeEvent.currentTarget.checked)}
            />
            <span className="text-body-md text-on-surface">Do this for all {waitingCount} duplicates</span>
          </label>
        ) : null}
        <div className="flex flex-wrap items-center justify-end gap-3">
          <Button type="button" data-autofocus className={SECONDARY_BUTTON_CLASS_NAME} onClick={() => choose("skip")}>
            Skip
          </Button>
          <Button type="button" className={SECONDARY_BUTTON_CLASS_NAME} onClick={() => choose("keep-both")}>
            Keep both
          </Button>
          <Button type="button" className={PRIMARY_BUTTON_CLASS_NAME} onClick={() => choose("replace")}>
            <MaterialIcon size="md" name="find_replace" />
            {replaceLabel}
          </Button>
        </div>
      </motion.div>
    </DialogBackdrop>
  )
}
