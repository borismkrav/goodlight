import type { PlanGear, PlanGearSource, PlanGearType } from "../../../api/planGearTypes.ts"

// The words and icons the Kit tab uses for a gear type and a source. The cards
// and the Add item form read them from here, so a lens is the same icon and the
// same word in both.

export const gearTypeLabels: Record<PlanGearType, string> = {
  camera: "Camera body",
  lens: "Lens",
  mount_adapter: "Mount adapter",
  other: "Other",
}

export const gearTypeIconNames: Record<PlanGearType, string> = {
  camera: "photo_camera",
  lens: "camera",
  mount_adapter: "settings_input_component",
  other: "backpack",
}

// The order a list of kit items reads in: the camera body first, then the
// lenses, then the adapters and everything else.
export const gearTypesInDisplayOrder: PlanGearType[] = ["camera", "lens", "mount_adapter", "other"]

export const gearSourceLabels: Record<PlanGearSource, string> = {
  owned: "Owned",
  rented: "Rented",
  borrowed: "Borrowed",
}

// The chip color of each source: owned items are quiet, a rental stands out
// because it costs money, and a borrowed item is green.
export const gearSourceChipClassNames: Record<PlanGearSource, string> = {
  owned: "bg-surface-container-high text-on-surface-variant",
  rented: "bg-primary-container/15 text-primary",
  borrowed: "bg-tertiary/15 text-tertiary",
}

// "$12.50" for a rental with a price, or null when the item has none. The
// currency code comes from the row, so a price in euros reads in euros.
export function rentalCostLabelOf(planGear: PlanGear): string | null {
  if (planGear.rental_cost === null || planGear.rental_currency === null) {
    return null
  }
  try {
    return new Intl.NumberFormat(undefined, {
      style: "currency",
      currency: planGear.rental_currency,
    }).format(planGear.rental_cost)
  } catch {
    // A currency code the browser does not know is shown as typed.
    return `${planGear.rental_cost.toFixed(2)} ${planGear.rental_currency}`
  }
}
