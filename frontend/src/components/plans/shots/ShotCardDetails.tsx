import type { PlanGear } from "../../../api/planGearTypes.ts"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { gearTypeIconNames, gearTypesInDisplayOrder } from "../kit/kitLabels.ts"

type ShotCardDetailsProps = {
  // The element id the card's expand button points at with `aria-controls`.
  detailsId: string
  // The whole description of the shot, which the closed card does not show, or
  // null when the shot has none.
  description: string | null
  // How the subject stands or moves, or null when the shot has no pose note.
  pose: string | null
  // How the shot is lit, or null when the shot has no lighting note.
  lighting: string | null
  // The kit items planned for the shot. Each one is its own chip below the
  // description, with the camera first and then the lenses. An item still
  // suggested on the Kit tab has a dashed chip, the same look as a suggestion
  // card, because it leaves the shot if the person dismisses it.
  plannedKitItems: PlanGear[]
}

const ACCEPTED_KIT_CHIP_CLASS_NAME = "bg-surface-container-high"
const SUGGESTED_KIT_CHIP_CLASS_NAME = "border border-dashed border-primary-container/40 bg-primary-container/5"

// The part of a shot card that is hidden until the card is opened: the whole
// description, the pose and lighting notes when the shot has them, then one chip
// for each planned kit item below them, the camera body first and then the lenses. The framing is a chip on the card's second line, so
// it stays visible while the card is closed.
// `whitespace-pre-line` keeps the line breaks the person typed.
export function ShotCardDetails({ detailsId, description, pose, lighting, plannedKitItems }: ShotCardDetailsProps) {
  const hasDescription = description !== null && description !== ""
  const creativeNotes = [
    { noteLabel: "Pose", noteText: pose },
    { noteLabel: "Lighting", noteText: lighting },
  ].filter((creativeNote) => creativeNote.noteText !== null && creativeNote.noteText !== "")
  // `sort` keeps the picked order between items of the same type.
  const kitItemsCameraFirst = [...plannedKitItems]
  kitItemsCameraFirst.sort(
    (firstKitItem, secondKitItem) =>
      gearTypesInDisplayOrder.indexOf(firstKitItem.gear_type) -
      gearTypesInDisplayOrder.indexOf(secondKitItem.gear_type),
  )
  return (
    <div
      id={detailsId}
      className="mt-3 flex flex-col gap-4 border-t border-surface-container-high/60 pt-3"
    >
      {hasDescription ? (
        <p className="whitespace-pre-line text-body-md text-on-surface-variant">{description}</p>
      ) : null}
      {creativeNotes.length === 0 ? null : (
        <dl className="flex flex-col gap-2">
          {creativeNotes.map((creativeNote) => (
            <div key={creativeNote.noteLabel} className="flex flex-col gap-1">
              <dt className="eyebrow-label">
                {creativeNote.noteLabel}
              </dt>
              <dd className="whitespace-pre-line text-body-md text-on-surface-variant">{creativeNote.noteText}</dd>
            </div>
          ))}
        </dl>
      )}
      {plannedKitItems.length === 0 ? null : (
        <ul className="flex flex-wrap items-center gap-2" aria-label="Kit for this shot">
          {kitItemsCameraFirst.map((plannedKitItem) => {
            const isSuggestedKitItem = plannedKitItem.plan_gear_status === "suggested"
            const chipStateClassName = isSuggestedKitItem ? SUGGESTED_KIT_CHIP_CLASS_NAME : ACCEPTED_KIT_CHIP_CLASS_NAME
            return (
              <li
                key={plannedKitItem.plan_gear_id}
                className={`inline-flex min-w-0 max-w-full items-center gap-1 rounded-full px-2 py-1 text-label-md text-on-surface-variant ${chipStateClassName}`}
              >
                <MaterialIcon size="xs" name={gearTypeIconNames[plannedKitItem.gear_type]} className="shrink-0" />
                <TruncatedText text={plannedKitItem.display_name} />
                {isSuggestedKitItem ? <span className="sr-only">(suggested, not yet accepted)</span> : null}
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
