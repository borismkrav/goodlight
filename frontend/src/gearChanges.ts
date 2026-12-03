// The Gear page and the Gear item in the left nav both show the person's gear,
// from the one copy in `gearInventoryStore.ts`. A Save or Unarchive pressed on a
// gear card in the session panel changes it, so the panel calls `notifyGearChanged`
// and the store loads the inventory again. The page's own menu actions get the
// whole inventory back in the reply, so they pass it along and the store keeps
// it without loading again.

import type { GearInventory } from "./api/types.ts"
import { createChangeNotifier } from "./changeNotifier.ts"

// The new inventory when the change's reply held it, or null when the store
// must load it again.
const gearChangeNotifier = createChangeNotifier<GearInventory | null>()

export const subscribeToGearChanges = gearChangeNotifier.subscribe

export function notifyGearChanged(changedInventory: GearInventory | null = null): void {
  gearChangeNotifier.notify(changedInventory)
}
