import { useRef, useState } from "react"
import { errorText } from "../../api/apiClient.ts"
import { ACCEPTED_IMAGE_TYPES } from "../../api/imageUploadLimits.ts"
import { removePersonPhoto, uploadPersonPhoto } from "../../api/personClient.ts"
import type { Person } from "../../api/types.ts"
import { Button } from "../../components/Button.tsx"
import { ErrorMessage } from "../../components/ErrorMessage.tsx"
import { MaterialIcon } from "../../components/MaterialIcon.tsx"
import { PersonAvatar } from "../../components/profiles/PersonAvatar.tsx"
import { useReplaceSelectedPerson, useSelectedPerson } from "../../contexts/selectedPersonContext.ts"
import { useShowSnackbar } from "../../contexts/snackbarContext.ts"

type PhotoRequestStatus = "idle" | "uploading" | "removing"

// The photo row on the Profile card: the large avatar, Change Photo, and
// Remove. A picked file is uploaded at once with
// `PUT /api/people/{person_id}/photo`, without the page's two-second wait,
// because the rest of the form is JSON and a file does not belong in it. The
// person the API returns replaces the one in `SelectedPersonContext`, so the
// sidebar and the session show the new photo without loading the person again,
// and the snackbar confirms it. A failure is shown under the photo row. The
// text fields the person is editing are not touched, because the form keeps
// its own copy of them.
export function ProfilePhotoField() {
  const person = useSelectedPerson()
  const replaceSelectedPerson = useReplaceSelectedPerson()
  const showSnackbar = useShowSnackbar()
  const photoFileInputRef = useRef<HTMLInputElement>(null)
  const [photoRequestStatus, setPhotoRequestStatus] = useState<PhotoRequestStatus>("idle")
  const [photoErrorMessage, setPhotoErrorMessage] = useState<string | null>(null)

  const hasPhoto = person.photo_url !== null
  const isPhotoRequestRunning = photoRequestStatus !== "idle"

  async function runPhotoRequest(
    requestStatus: PhotoRequestStatus,
    sendPhotoRequest: () => Promise<Person>,
    successMessage: string,
    failureMessage: string,
  ) {
    setPhotoRequestStatus(requestStatus)
    setPhotoErrorMessage(null)
    try {
      replaceSelectedPerson(await sendPhotoRequest())
      showSnackbar({ tone: "success", message: successMessage })
    } catch (error: unknown) {
      setPhotoErrorMessage(errorText(error, failureMessage))
    } finally {
      setPhotoRequestStatus("idle")
    }
  }

  function uploadPickedFile(pickedFiles: FileList | null) {
    const pickedFile = pickedFiles?.item(0) ?? null
    if (pickedFile === null) {
      return
    }
    void runPhotoRequest(
      "uploading",
      () => uploadPersonPhoto(person.person_id, pickedFile),
      "Photo updated",
      "Your photo could not be uploaded.",
    )
  }

  function removePhoto() {
    void runPhotoRequest(
      "removing",
      () => removePersonPhoto(person.person_id),
      "Photo removed",
      "Your photo could not be removed.",
    )
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col items-start gap-6 rounded-shape-md bg-surface-container p-4 page-medium:flex-row page-medium:items-center">
        <div className="relative">
          <PersonAvatar person={person} size="large" />
          <span className="absolute right-0 bottom-0 flex h-6 w-6 items-center justify-center rounded-full bg-primary-container text-on-primary-container shadow-raised">
            <MaterialIcon size="xs" name="photo_camera" />
          </span>
        </div>
        <div className="flex flex-col gap-2">
          <div className="flex items-center gap-3">
            {/* Hidden because a file input cannot be styled; Change Photo clicks it. Clearing
                `value` after each pick lets the person pick the same file again after an error. */}
            <input
              ref={photoFileInputRef}
              type="file"
              accept={ACCEPTED_IMAGE_TYPES}
              className="hidden"
              onChange={(event) => {
                uploadPickedFile(event.target.files)
                event.target.value = ""
              }}
            />
            <Button
              type="button"
              disabled={isPhotoRequestRunning}
              onClick={() => photoFileInputRef.current?.click()}
              className="flex cursor-pointer items-center gap-2 rounded-shape-sm bg-surface-container-high px-4 h-control-md text-label-lg text-on-surface shadow-raised transition-colors enabled:hover:bg-surface-container-highest disabled:cursor-not-allowed disabled:opacity-50"
            >
              {photoRequestStatus === "uploading" ? (
                <>
                  <MaterialIcon size="sm" name="progress_activity" className="animate-spin" />
                  <span>Uploading…</span>
                </>
              ) : (
                <span>Change Photo</span>
              )}
            </Button>
            <Button
              type="button"
              disabled={!hasPhoto || isPhotoRequestRunning}
              onClick={removePhoto}
              className="cursor-pointer rounded-shape-sm bg-transparent px-3 h-control-md text-label-lg text-error transition-colors enabled:hover:bg-surface-container-high disabled:cursor-not-allowed disabled:opacity-50"
            >
              {photoRequestStatus === "removing" ? "Removing…" : "Remove"}
            </Button>
          </div>
          <span className="text-label-md text-outline">JPG, PNG, or WebP up to 25 MB. Cropped to a centered square.</span>
        </div>
      </div>
      {photoErrorMessage === null ? null : <ErrorMessage message={photoErrorMessage} />}
    </div>
  )
}
