import { MasonryPhotoAlbum, type Photo } from "react-photo-album"
import "react-photo-album/masonry.css"
import type { PlanReference } from "../../../api/planReferenceTypes.ts"
import type { ReferenceSelection } from "../../../hooks/useReferenceSelection.ts"
import type { ReferenceDropIndicator } from "../../../hooks/useMoodboardDrag.ts"
import { MASONRY_SPACING_PX, masonryColumnCountFor } from "../../../moodboard/moodboardLayout.ts"
import type { ContextMenuPosition } from "../../contextMenuPosition.ts"
import { DraggableReferenceTile } from "./DraggableReferenceTile.tsx"

// The photo the masonry layout is given for one reference: the address and the
// stored size the layout needs, and the reference itself for the tile.
type ReferencePhoto = Photo & {
  planReference: PlanReference
}

type MoodboardMasonryProps = {
  planReferences: PlanReference[]
  isDragEnabled: boolean
  // The pictures carried with the dragged one, which fade while it is held, and
  // where the dragged picture will land, so the tile beside that place can draw a line.
  carriedReferenceIds: string[]
  dropIndicator: ReferenceDropIndicator | null
  selection: ReferenceSelection
  onOpenDetails: (planReferenceId: string) => void
  // Opens the picture's right-click menu at the pointer.
  onOpenMenu: (planReferenceId: string, position: ContextMenuPosition) => void
}

function buildReferencePhoto(planReference: PlanReference): ReferencePhoto {
  return {
    key: planReference.plan_reference_id,
    src: planReference.image_url,
    width: planReference.image_width_px,
    height: planReference.image_height_px,
    planReference,
  }
}

// The pictures of one folder in a masonry layout: columns of equal width where
// each picture keeps its own shape, so a tall portrait, a square, and a panorama
// sit side by side with no cropping and no empty strips. `react-photo-album`
// measures the board, picks the column count with `masonryColumnCountFor`,
// and puts each picture, in order, in the column that is shortest so far. Reading
// order therefore runs across the top and then down, and a picture's place is its
// index in the folder.
//
// The library only computes the layout. Each tile is drawn by
// `DraggableReferenceTile` through `render.photo`, so tiles are real React
// components that can be dragged and opened.
export function MoodboardMasonry({
  planReferences,
  isDragEnabled,
  carriedReferenceIds,
  dropIndicator,
  selection,
  onOpenDetails,
  onOpenMenu,
}: MoodboardMasonryProps) {
  const referencePhotos = planReferences.map(buildReferencePhoto)
  return (
    <MasonryPhotoAlbum<ReferencePhoto>
      photos={referencePhotos}
      columns={masonryColumnCountFor}
      spacing={MASONRY_SPACING_PX}
      render={{
        photo: (_photoProps, { photo }) => (
          <DraggableReferenceTile
            key={photo.key}
            view="cards"
            planReference={photo.planReference}
            isDragEnabled={isDragEnabled}
            dropSide={
              photo.planReference.plan_reference_id === dropIndicator?.planReferenceId ? dropIndicator.side : null
            }
            isSelecting={selection.isSelecting}
            isSelected={selection.selectedReferenceIds.includes(photo.planReference.plan_reference_id)}
            isCarriedWithSelection={carriedReferenceIds.includes(photo.planReference.plan_reference_id)}
            onOpenDetails={onOpenDetails}
            onOpenMenu={onOpenMenu}
            onToggleSelected={selection.toggleReference}
          />
        ),
      }}
    />
  )
}
