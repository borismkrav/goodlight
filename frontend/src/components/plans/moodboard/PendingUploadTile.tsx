import type { PendingReferenceUpload } from "../../../hooks/useReferenceUploadQueue.ts"
import { Button } from "../../Button.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { MOODBOARD_FILLED_TILE_CLASS_NAME, MOODBOARD_TILE_SHAPE_CLASS_NAME } from "./moodboardTileStyles.ts"

type PendingUploadTileProps = {
  pendingUpload: PendingReferenceUpload
  onRetry: (pendingUploadId: string) => void
  onRemove: (pendingUploadId: string) => void
}

// Retry and Remove are small because the tile is small: two 40px buttons side
// by side would not fit in a square on a phone.
const SMALL_BUTTON_CLASS_NAME =
  "flex h-control-sm shrink-0 cursor-pointer items-center gap-1 rounded-shape-sm bg-surface-container-high px-3 text-label-lg text-on-surface transition-colors duration-short ease-standard hover:bg-surface-bright"

// A picture that is not on the board yet, drawn in the grid where it will
// appear. The local file is shown dimmed under a status, so the person sees
// which file the status belongs to. The status is always words and an icon,
// never only a color:
//
// - waiting: the file is queued behind the one being sent.
// - uploading: the percentage sent, then "Saving…" once all bytes arrived and
//   the server is shrinking the picture. The word is "Replacing" when the file
//   swaps the picture of one already on the board.
// - failed: the reason, with Retry when sending again can work and Remove to
//   drop it. The pictures that already saved are not touched.
//
// The tile is only a promise until the server confirms: when the upload
// succeeds, `useReferenceUploadQueue` removes this tile and the saved
// `ReferenceTile` takes its place.
export function PendingUploadTile({ pendingUpload, onRetry, onRemove }: PendingUploadTileProps) {
  const { pendingUploadId, imageFile, previewUrl, status, fractionUploaded, failureMessage, canRetry, replacedReferenceId } =
    pendingUpload
  const sendingVerb = replacedReferenceId === null ? "Uploading" : "Replacing"
  const uploadPercent = Math.round(fractionUploaded * 100)
  const removeButton = (
    <Button
      type="button"
      aria-label={`Remove ${imageFile.name}`}
      className={SMALL_BUTTON_CLASS_NAME}
      onClick={() => onRemove(pendingUploadId)}
    >
      <MaterialIcon size="sm" name="close" />
      Remove
    </Button>
  )

  return (
    <figure className={`${MOODBOARD_TILE_SHAPE_CLASS_NAME} ${MOODBOARD_FILLED_TILE_CLASS_NAME}`}>
      {previewUrl === null ? null : (
        <img alt="" src={previewUrl} className="absolute inset-0 size-full object-contain opacity-40" />
      )}
      <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 p-3 text-center">
        {status === "waiting" ? (
          <>
            <MaterialIcon size="lg" name="schedule" className="text-on-surface-variant" />
            <span className="text-body-md text-on-surface">Waiting…</span>
            {removeButton}
          </>
        ) : null}
        {status === "uploading" ? (
          <>
            <MaterialIcon size="lg" name="progress_activity" className="animate-spin text-primary" />
            <span className="text-body-md text-on-surface">
              {uploadPercent < 100 ? `${sendingVerb}… ${uploadPercent}%` : "Saving…"}
            </span>
            <div
              role="progressbar"
              aria-label={`${sendingVerb} ${imageFile.name}`}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={uploadPercent}
              className="h-1 w-3/4 overflow-hidden rounded-full bg-surface-container-high"
            >
              <div className="h-full bg-primary-container" style={{ width: `${uploadPercent}%` }} />
            </div>
          </>
        ) : null}
        {status === "failed" ? (
          <>
            <MaterialIcon size="lg" name="error" className="text-error" />
            <TruncatedText as="div" text={imageFile.name} className="max-w-full text-label-md text-on-surface-variant" />
            <TruncatedText
              as="div"
              text={failureMessage ?? "The picture could not be uploaded."}
              maxLines={3}
              className="text-body-sm font-medium text-error"
            />
            <div className="flex flex-wrap items-center justify-center gap-2">
              {canRetry ? (
                <Button
                  type="button"
                  aria-label={`Retry ${imageFile.name}`}
                  className={SMALL_BUTTON_CLASS_NAME}
                  onClick={() => onRetry(pendingUploadId)}
                >
                  <MaterialIcon size="sm" name="refresh" />
                  Retry
                </Button>
              ) : null}
              {removeButton}
            </div>
          </>
        ) : null}
      </div>
    </figure>
  )
}
