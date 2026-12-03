import { useState, type ReactNode } from "react"
import type { PlanReference } from "../../../api/planReferenceTypes.ts"
import { Button } from "../../Button.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { MOODBOARD_FILLED_TILE_CLASS_NAME } from "./moodboardTileStyles.ts"
import { ReferenceTagChips } from "./ReferenceTagChips.tsx"

type ReferenceTileProps = {
  planReference: PlanReference
  // The grip that picks the tile up, or null while dragging is off (a tag
  // filter is applied). The wrapper that makes the tile draggable builds it.
  dragHandle: ReactNode
  onOpenDetails: (planReferenceId: string) => void
  // True while select mode is on: pressing the tile then selects or deselects
  // it, and a check circle shows whether it is selected.
  isSelecting: boolean
  isSelected: boolean
  onToggleSelected: (planReferenceId: string) => void
}

// One picture on the mood board, drawn at its own shape. The tile fills the box
// its parent gives it, and the parent sets that box to the picture's aspect
// ratio from the stored width and height, so `object-cover` fits the picture
// exactly: nothing is cropped or stretched, and the board does not jump while
// pictures load. A picture that fails to load shows a tidy placeholder instead
// of a broken-image icon.
//
// The tile is a button: pressing it opens the details dialog, where the caption,
// the tags, the folder, and Delete are edited. The tile is small and its shape
// is the picture's, so a wide panorama is too short to hold a form. On hover, on
// keyboard focus, and always on a touch screen (which has no hover), the grip
// and a glass bar with the caption and the first tags appear over the picture.
//
// In select mode the same press selects the tile instead of opening it: a ring
// goes around a selected tile and a check circle in its top right corner is
// filled. The circle is drawn on every tile while select mode is on, so the
// person can see that pressing a tile selects it.
export function ReferenceTile({
  planReference,
  dragHandle,
  onOpenDetails,
  isSelecting,
  isSelected,
  onToggleSelected,
}: ReferenceTileProps) {
  // The picture address that failed to load. A different address gets a fresh try.
  const [failedImageUrl, setFailedImageUrl] = useState<string | null>(null)
  const imageFailedToLoad = failedImageUrl === planReference.image_url
  const hasCaption = planReference.caption !== ""
  const hasTags = planReference.tags.length > 0
  const detailsLabel = hasCaption ? `Open details: ${planReference.caption}` : "Open picture details"
  const selectLabel = hasCaption ? `Select ${planReference.caption}` : "Select picture"

  return (
    <figure
      className={`group relative size-full overflow-hidden rounded-shape-md transition-shadow duration-short ease-standard hover:shadow-floating ${MOODBOARD_FILLED_TILE_CLASS_NAME}`}
    >
      {imageFailedToLoad ? (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-1 bg-surface-container px-3 text-center">
          <MaterialIcon size="lg" name="broken_image" className="text-outline" />
          <span className="text-label-md text-on-surface-variant">This picture could not be loaded</span>
        </div>
      ) : (
        <img
          alt=""
          src={planReference.image_url}
          loading="lazy"
          draggable={false}
          className="size-full object-cover"
          onError={() => setFailedImageUrl(planReference.image_url)}
        />
      )}
      <Button
        type="button"
        aria-label={isSelecting ? selectLabel : detailsLabel}
        aria-pressed={isSelecting ? isSelected : undefined}
        className="absolute inset-0 cursor-pointer rounded-shape-md focus-visible:ring-2 focus-visible:ring-primary-container"
        onClick={() =>
          isSelecting ? onToggleSelected(planReference.plan_reference_id) : onOpenDetails(planReference.plan_reference_id)
        }
      />
      {isSelected ? (
        // A separate layer, because a ring on the figure itself would be painted under the picture.
        <div className="pointer-events-none absolute inset-0 rounded-shape-md bg-primary-container/10 ring-4 ring-primary-container ring-inset" />
      ) : null}
      {isSelecting ? (
        <div className="pointer-events-none absolute top-2 right-2 flex rounded-full bg-surface-container-lowest/80 shadow-floating backdrop-blur-xl">
          <MaterialIcon
            size="lg"
            name={isSelected ? "check_circle" : "radio_button_unchecked"}
            className={isSelected ? "text-primary-container" : "text-on-surface"}
          />
        </div>
      ) : null}
      {dragHandle === null ? null : (
        <div className="absolute top-2 left-2 rounded-full bg-surface-container-lowest/80 opacity-0 shadow-floating backdrop-blur-xl transition-opacity duration-short ease-standard group-focus-within:opacity-100 group-hover:opacity-100 pointer-coarse:opacity-100">
          {dragHandle}
        </div>
      )}
      {hasCaption || hasTags ? (
        <figcaption className="pointer-events-none absolute inset-x-0 bottom-0 flex flex-col gap-1 bg-surface-container-lowest/85 px-3 py-2 opacity-0 backdrop-blur-xl transition-opacity duration-short ease-standard group-focus-within:opacity-100 group-hover:opacity-100 pointer-coarse:opacity-100">
          {hasCaption ? (
            <TruncatedText
              as="div"
              text={planReference.caption}
              className="text-body-md text-on-surface"
            />
          ) : null}
          <ReferenceTagChips tags={planReference.tags} />
        </figcaption>
      ) : null}
    </figure>
  )
}
