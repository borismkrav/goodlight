import type { PlanGear } from "../../../api/planGearTypes.ts"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { PlanItemCard, RowIconButton, SuggestionButtons } from "../PlanItemParts.tsx"
import {
  gearSourceChipClassNames,
  gearSourceLabels,
  gearTypeIconNames,
  gearTypeLabels,
  rentalCostLabelOf,
} from "./kitLabels.ts"

type KitItemCardProps = {
  planGear: PlanGear
  // Accept a suggestion. Only a suggested item has this button.
  onAccept: () => void
  // Dismiss a suggestion, or remove an accepted item.
  onRemove: () => void
}

// One item of the kit list. An accepted item is a solid card with a Remove
// button. A suggestion from Claude is a dashed amber card with Accept and
// Dismiss, so it reads as "waiting for you" and is not mistaken for kit that
// is already packed.
export function KitItemCard({ planGear, onAccept, onRemove }: KitItemCardProps) {
  const isSuggestion = planGear.plan_gear_status === "suggested"
  const rentalCostLabel = rentalCostLabelOf(planGear)

  return (
    <PlanItemCard isSuggestion={isSuggestion} className="flex flex-col gap-3 p-4">
      <div className="flex items-center gap-4">
        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-shape-sm border border-primary/20 bg-primary-container/15 text-primary">
          <MaterialIcon size="lg" name={gearTypeIconNames[planGear.gear_type]} />
        </div>
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <TruncatedText
            as="div"
            text={planGear.display_name}
            className="text-title-md font-semibold text-on-surface"
          />
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center rounded-full px-2 py-1 text-label-md ${gearSourceChipClassNames[planGear.gear_source]}`}
            >
              {gearSourceLabels[planGear.gear_source]}
            </span>
            <span className="text-label-md text-outline">{gearTypeLabels[planGear.gear_type]}</span>
            {rentalCostLabel === null ? null : (
              <span className="text-label-md font-medium text-on-surface-variant">{rentalCostLabel}</span>
            )}
          </div>
        </div>
        {isSuggestion ? null : (
          <RowIconButton
            label="Remove from the kit list"
            ariaLabel={`Remove ${planGear.display_name}`}
            iconName="close"
            onPress={onRemove}
          />
        )}
      </div>
      {isSuggestion ? (
        <div className="flex flex-wrap items-center gap-2">
          <SuggestionButtons onAccept={onAccept} onDismiss={onRemove} />
        </div>
      ) : null}
    </PlanItemCard>
  )
}
