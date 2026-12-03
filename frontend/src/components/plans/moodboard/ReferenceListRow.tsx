import { useState, type ReactNode } from "react"
import type { PlanReference } from "../../../api/planReferenceTypes.ts"
import { Button } from "../../Button.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { MOODBOARD_FILLED_TILE_CLASS_NAME } from "./moodboardTileStyles.ts"
import { ReferenceTagChips } from "./ReferenceTagChips.tsx"

type ReferenceListRowProps = {
  planReference: PlanReference
  // The grip that picks the row up, or null while dragging is off (a tag
  // filter is applied). The wrapper that makes the row draggable builds it.
  dragHandle: ReactNode
  onOpenDetails: (planReferenceId: string) => void
  // True while select mode is on: pressing the row then selects or deselects
  // it, and a check circle shows whether it is selected.
  isSelecting: boolean
  isSelected: boolean
  onToggleSelected: (planReferenceId: string) => void
}

// One picture on the mood board in the list view: a small square thumbnail, the
// caption, and the first tags, in a row as wide as the board. The list view
// exists so the words of every picture can be read at a glance, which the
// card view only shows while the pointer is over a tile. The thumbnail is cropped
// to a square with `object-cover`; the card view shows the whole picture.
//
// Like `ReferenceTile`, the row is a button: pressing it opens the details
// dialog, or selects the row in select mode, where a ring goes around a
// selected row and the check circle at its right end is filled. The grip is
// always shown, because a row has no picture area to reveal it over.
export function ReferenceListRow({
  planReference,
  dragHandle,
  onOpenDetails,
  isSelecting,
  isSelected,
  onToggleSelected,
}: ReferenceListRowProps) {
  // The picture address that failed to load. A different address gets a fresh try.
  const [failedImageUrl, setFailedImageUrl] = useState<string | null>(null)
  const imageFailedToLoad = failedImageUrl === planReference.image_url
  const hasCaption = planReference.caption !== ""
  const detailsLabel = hasCaption ? `Open details: ${planReference.caption}` : "Open picture details"
  const selectLabel = hasCaption ? `Select ${planReference.caption}` : "Select picture"

  return (
    <div
      className={`relative flex items-center gap-3 rounded-shape-md p-2 transition-shadow duration-short ease-standard hover:shadow-floating ${MOODBOARD_FILLED_TILE_CLASS_NAME}`}
    >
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
        // A separate layer, because a ring on the row itself would be painted under its content.
        <div className="pointer-events-none absolute inset-0 rounded-shape-md bg-primary-container/10 ring-4 ring-primary-container ring-inset" />
      ) : null}
      {dragHandle === null ? null : <div className="relative shrink-0">{dragHandle}</div>}
      <div className="size-16 shrink-0 overflow-hidden rounded-shape-sm bg-surface-container-lowest">
        {imageFailedToLoad ? (
          <div className="flex size-full items-center justify-center">
            <MaterialIcon size="lg" name="broken_image" className="text-outline" />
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
      </div>
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        {hasCaption ? (
          <TruncatedText as="div" text={planReference.caption} maxLines={2} className="text-body-md text-on-surface" />
        ) : (
          <span className="text-body-md text-outline">No caption</span>
        )}
        <ReferenceTagChips tags={planReference.tags} />
      </div>
      {isSelecting ? (
        <MaterialIcon
          size="lg"
          name={isSelected ? "check_circle" : "radio_button_unchecked"}
          className={`pointer-events-none relative mr-2 shrink-0 ${isSelected ? "text-primary-container" : "text-on-surface-variant"}`}
        />
      ) : null}
    </div>
  )
}
