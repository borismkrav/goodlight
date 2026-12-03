import type { GearInventory } from "../api/types.ts"
import { gearInventoryStore } from "../gearInventoryStore.ts"
import { useSharedResource } from "./useSharedResource.ts"

// The items the person owns and has not archived, across bodies, lenses, and
// adapters. The left nav and the Gear page header both show this number.
export function countOwnedGearItems(inventory: GearInventory): number {
  const allItems = [...inventory.cameras, ...inventory.lenses, ...inventory.mount_adapters]
  const ownedItems = allItems.filter((item) => !item.is_archived)
  return ownedItems.length
}

// The number the left nav shows next to Gear. It counts the shared gear
// inventory, which is the same copy the Gear page shows, so the count follows
// every change from a session card or from the Gear page without a request of its
// own. Null while it loads or when the inventory could not be read, so the nav
// shows no number instead of a wrong one.
export function useGearItemCount(): number | null {
  const { data: inventory } = useSharedResource(gearInventoryStore)
  return inventory === null ? null : countOwnedGearItems(inventory)
}
