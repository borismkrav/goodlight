import type { PlanReference } from "../../../api/planReferenceTypes.ts"
import { flattenBoardGroups, type BoardGroup } from "../../../moodboard/moodboardBoard.ts"
import type { MoodboardGrouping } from "../moodboard/MoodboardGroupingToggle.tsx"
import { PrintEmptyMessage, PrintGroupHeading } from "./PrintSectionParts.tsx"

// One picture with its caption and tags. The `width` and `height` attributes
// give the picture its shape before it has loaded, so the columns are laid out
// once and do not shift while Chromium waits for the pictures.
// A picture saved from Pinterest (it has a `source_url`) prints as the picture
// alone: its caption is Pinterest's description of the pin, which is long and
// not written by the person, so it would only clutter the page.
function PrintedReference({ planReference }: { planReference: PlanReference }) {
  const isFromPinterest = planReference.source_url !== ""
  const hasCaption = !isFromPinterest && planReference.caption !== ""
  const hasTags = !isFromPinterest && planReference.tags.length > 0
  return (
    <figure className="mb-4 flex flex-col gap-2 break-inside-avoid">
      <img
        alt={isFromPinterest ? "" : planReference.caption}
        src={planReference.image_url}
        width={planReference.image_width_px}
        height={planReference.image_height_px}
        className="h-auto w-full rounded-shape-md bg-surface-container object-cover"
      />
      {hasCaption || hasTags ? (
        <figcaption className="flex flex-col gap-1">
          {hasCaption ? <span className="text-body-sm text-on-surface">{planReference.caption}</span> : null}
          {hasTags ? (
            <span className="text-label-md text-primary">
              {planReference.tags.map((tag) => `#${tag}`).join("  ")}
            </span>
          ) : null}
        </figcaption>
      ) : null}
    </figure>
  )
}

type MoodboardPrintSectionProps = {
  boardGroups: BoardGroup[]
  moodboardGrouping: MoodboardGrouping
}

// The Moodboard tab on paper, with its pictures in six columns, the way the
// tab's masonry lays them out. In the "folders" grouping each folder is printed
// in board order, and the unsorted pictures come first, as on the board, with a
// heading only when the board also has folders to tell them apart from. In the
// "flat" grouping every picture runs on in board order under no headings, the
// same `flattenBoardGroups` the tab's flat view draws.
export function MoodboardPrintSection({ boardGroups, moodboardGrouping }: MoodboardPrintSectionProps) {
  const printedGroups = moodboardGrouping === "flat" ? [flattenBoardGroups(boardGroups)] : boardGroups
  const groupsWithPictures = printedGroups.filter((boardGroup) => boardGroup.references.length > 0)
  if (groupsWithPictures.length === 0) {
    return <PrintEmptyMessage message="No references on the moodboard yet." />
  }
  const boardHasFolders = printedGroups.some((boardGroup) => boardGroup.folder !== null)

  return (
    <div className="flex flex-col gap-10">
      {groupsWithPictures.map((boardGroup) => {
        const pictureCount = boardGroup.references.length
        const showsHeading = boardGroup.folder !== null || boardHasFolders
        return (
          <div key={boardGroup.folder?.plan_reference_folder_id ?? "unsorted"}>
            {showsHeading ? (
              <PrintGroupHeading detail={`${pictureCount} ${pictureCount === 1 ? "reference" : "references"}`}>
                {boardGroup.folder?.folder_name ?? "Unsorted"}
              </PrintGroupHeading>
            ) : null}
            <div className="columns-6 gap-4">
              {boardGroup.references.map((planReference) => (
                <PrintedReference key={planReference.plan_reference_id} planReference={planReference} />
              ))}
            </div>
          </div>
        )
      })}
    </div>
  )
}
