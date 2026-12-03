import { useEffect, useRef, useState } from "react"
import { ACCEPTED_IMAGE_TYPES, imageFileProblemOf } from "../../api/imageUploadLimits.ts"
import type { Participant } from "../../api/participantTypes.ts"
import { photoChangeThatShowsNoPhoto, type ParticipantPhotoChange } from "../../participants/participantPhotoChange.ts"
import { Button } from "../Button.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { ParticipantAvatar } from "./ParticipantAvatar.tsx"

type ParticipantPhotoFieldProps = {
  // The names typed in the form so far, so the initials follow the typing while
  // the contact has no photo.
  names: Pick<Participant, "first_name" | "last_name" | "display_name">
  // The photo the contact has now, or null. It is null for a contact being added.
  storedPhotoUrl: string | null
  photoChange: ParticipantPhotoChange
  isDisabled: boolean
  onPhotoChange: (photoChange: ParticipantPhotoChange) => void
}

// Releases the browser's copy of a picked file. Other kinds of change hold none.
function revokePreviewUrlOf(photoChange: ParticipantPhotoChange) {
  if (photoChange.kind === "replace") {
    URL.revokeObjectURL(photoChange.previewUrl)
  }
}

// The photo row of the contact form: the avatar, Choose photo or Change photo,
// and Remove. It looks and works like the photo row on the personal settings
// page, with one difference. A picked file is not uploaded at once, because an
// Add contact form has no contact to upload it to yet. The file is kept in the
// form's `photoChange`, shown here straight from the browser's memory, and sent
// when Save is pressed. A file that is not an image, or is over the size limit,
// is refused here with the same sentence the API would give.
export function ParticipantPhotoField({
  names,
  storedPhotoUrl,
  photoChange,
  isDisabled,
  onPhotoChange,
}: ParticipantPhotoFieldProps) {
  const photoFileInputRef = useRef<HTMLInputElement>(null)
  const latestPhotoChangeRef = useRef(photoChange)
  const [photoProblem, setPhotoProblem] = useState<string | null>(null)

  useEffect(() => {
    latestPhotoChangeRef.current = photoChange
  }, [photoChange])

  // The browser keeps a picked file in memory until its preview address is
  // revoked, so the address is revoked when the form closes. `changePhoto`
  // revokes it when the file is replaced or removed.
  useEffect(() => {
    return () => revokePreviewUrlOf(latestPhotoChangeRef.current)
  }, [])

  let shownPhotoUrl: string | null = storedPhotoUrl
  if (photoChange.kind === "replace") {
    shownPhotoUrl = photoChange.previewUrl
  } else if (photoChange.kind === "remove") {
    shownPhotoUrl = null
  }

  function changePhoto(newPhotoChange: ParticipantPhotoChange) {
    revokePreviewUrlOf(photoChange)
    onPhotoChange(newPhotoChange)
  }

  function keepPickedFile(pickedFiles: FileList | null) {
    const newFile = pickedFiles?.item(0) ?? null
    if (newFile === null) {
      return
    }
    const fileProblem = imageFileProblemOf(newFile)
    setPhotoProblem(fileProblem)
    if (fileProblem === null) {
      changePhoto({ kind: "replace", file: newFile, previewUrl: URL.createObjectURL(newFile) })
    }
  }

  function removePhoto() {
    setPhotoProblem(null)
    changePhoto(photoChangeThatShowsNoPhoto(storedPhotoUrl))
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-4">
        <div className="relative">
          <ParticipantAvatar participant={{ ...names, photo_url: shownPhotoUrl }} size="lg" />
          <span className="absolute right-0 bottom-0 flex h-6 w-6 items-center justify-center rounded-full bg-primary-container text-on-primary-container shadow-raised">
            <MaterialIcon size="xs" name="photo_camera" />
          </span>
        </div>
        <div className="flex flex-col gap-2">
          <div className="flex items-center gap-3">
            {/* Hidden because a file input cannot be styled; the button clicks it. Clearing
                `value` after each pick lets the person pick the same file again after a refusal. */}
            <input
              ref={photoFileInputRef}
              type="file"
              accept={ACCEPTED_IMAGE_TYPES}
              disabled={isDisabled}
              className="hidden"
              onChange={(changeEvent) => {
                keepPickedFile(changeEvent.target.files)
                changeEvent.target.value = ""
              }}
            />
            <Button
              type="button"
              disabled={isDisabled}
              onClick={() => photoFileInputRef.current?.click()}
              className="h-control-md cursor-pointer rounded-shape-sm bg-surface-container-high px-4 text-label-lg text-on-surface shadow-raised transition-colors enabled:hover:bg-surface-container-highest disabled:cursor-not-allowed disabled:opacity-50"
            >
              {shownPhotoUrl === null ? "Choose photo" : "Change photo"}
            </Button>
            <Button
              type="button"
              disabled={isDisabled || shownPhotoUrl === null}
              onClick={removePhoto}
              className="h-control-md cursor-pointer rounded-shape-sm bg-transparent px-3 text-label-lg text-error transition-colors enabled:hover:bg-surface-container-high disabled:cursor-not-allowed disabled:opacity-50"
            >
              Remove
            </Button>
          </div>
          <span className="text-body-sm text-outline">
            JPG, PNG, or WebP up to 25 MB. Cropped to a centered square. Saved with the contact.
          </span>
        </div>
      </div>
      {photoProblem === null ? null : (
        <p role="alert" className="text-body-md text-error">
          {photoProblem}
        </p>
      )}
    </div>
  )
}
