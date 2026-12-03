import { PRIMARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { Button } from "../../Button.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"

type MoodboardEmptyDropZoneProps = {
  // True while pictures are held over the board, so the zone draws its amber highlight.
  isDraggingPictures: boolean
  onChooseFiles: () => void
}

// What the Moodboard tab shows while the board has no pictures, with or without
// folders: one dashed zone with a single "Add images" button. Pressing the button
// opens the file picker at once, and the chosen pictures upload with no second
// confirmation. The drop itself is handled by
// the element around the zone in `PlanMoodboardTab`, so a picture dropped
// anywhere on the zone is taken, and this component only draws the highlight.
export function MoodboardEmptyDropZone({ isDraggingPictures, onChooseFiles }: MoodboardEmptyDropZoneProps) {
  const zoneStateClassName = isDraggingPictures
    ? "border-primary-container bg-primary-container/10"
    : "border-surface-container-high bg-surface-container-low"
  return (
    <div
      className={`flex min-h-52 flex-col items-center justify-center gap-3 rounded-shape-md border-2 border-dashed px-6 py-8 text-center transition-colors duration-short ease-standard ${zoneStateClassName}`}
    >
      <MaterialIcon size="xl" name="add_photo_alternate" className="text-primary" />
      <div className="flex flex-col gap-1">
        <h3 className="text-title-md font-semibold text-on-surface">Build your moodboard</h3>
        <p className="text-body-md text-on-surface-variant">
          Drop photos here to capture the look and feel of your shoot.
        </p>
      </div>
      <Button type="button" className={PRIMARY_BUTTON_CLASS_NAME} onClick={onChooseFiles}>
        <MaterialIcon size="md" name="add" />
        Add images
      </Button>
      <span className="text-label-md text-outline">JPG, PNG, or WebP up to 25 MB each.</span>
    </div>
  )
}
