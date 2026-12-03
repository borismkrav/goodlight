import type { PlanGear } from "../../../api/planGearTypes.ts"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import {
  gearSourceChipClassNames,
  gearSourceLabels,
  gearTypeIconNames,
  gearTypeLabels,
  gearTypesInDisplayOrder,
  rentalCostLabelOf,
} from "../kit/kitLabels.ts"
import { PrintChip, PrintEmptyMessage, PrintGroupHeading } from "./PrintSectionParts.tsx"

// The Kit tab on paper, as a packing list: the accepted items grouped by gear
// type in the order a bag is packed (camera bodies, then lenses, then the
// rest), each with where it comes from and what a rental costs.
export function KitPrintSection({ planGear }: { planGear: PlanGear[] }) {
  const acceptedItems = planGear.filter((item) => item.plan_gear_status === "accepted")
  if (acceptedItems.length === 0) {
    return <PrintEmptyMessage message="No kit on the list yet." />
  }

  return (
    <div className="flex flex-col gap-8">
      {gearTypesInDisplayOrder.map((gearType) => {
        const itemsOfType = acceptedItems.filter((item) => item.gear_type === gearType)
        if (itemsOfType.length === 0) {
          return null
        }
        return (
          <div key={gearType}>
            <PrintGroupHeading detail={`${itemsOfType.length}`}>{gearTypeLabels[gearType]}</PrintGroupHeading>
            <ul className="grid grid-cols-2 gap-3">
              {itemsOfType.map((item) => {
                const rentalCostLabel = rentalCostLabelOf(item)
                return (
                  <li
                    key={item.plan_gear_id}
                    className="flex items-center gap-4 rounded-shape-md border border-surface-container-high bg-surface-container p-4 break-inside-avoid"
                  >
                    <span className="flex size-10 shrink-0 items-center justify-center rounded-shape-sm bg-surface-container-high text-primary">
                      <MaterialIcon size="md" name={gearTypeIconNames[item.gear_type]} />
                    </span>
                    <div className="flex min-w-0 flex-1 flex-col gap-1">
                      <span className="text-title-md text-on-surface">{item.display_name}</span>
                      {rentalCostLabel === null ? null : (
                        <span className="text-body-sm text-on-surface-variant">{rentalCostLabel}</span>
                      )}
                    </div>
                    <PrintChip
                      label={gearSourceLabels[item.gear_source]}
                      className={gearSourceChipClassNames[item.gear_source]}
                    />
                  </li>
                )
              })}
            </ul>
          </div>
        )
      })}
    </div>
  )
}
