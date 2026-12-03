import { getGearInventory } from "./api/gearClient.ts"
import type { GearInventory } from "./api/types.ts"
import { subscribeToGearChanges } from "./gearChanges.ts"
import { readSelectedPersonId } from "./selectedPerson.ts"
import { createSharedResourceStore } from "./sharedResourceStore.ts"

// The one copy of the person's gear inventory. The Gear page and the left
// nav's gear count both read it with `useSharedResource(gearInventoryStore)`,
// so opening the Gear page does not download the inventory a second time.
export const gearInventoryStore = createSharedResourceStore<GearInventory>({
  loadResource: getGearInventory,
  readCurrentPersonId: readSelectedPersonId,
})

// A change that came with the new inventory (a menu action on the Gear page)
// is stored as it is. A change without one (a Save on a gear card in the session
// panel) makes the store load the inventory again.
subscribeToGearChanges((changedInventory) => {
  if (changedInventory === null) {
    gearInventoryStore.invalidate()
    return
  }
  gearInventoryStore.replaceData(changedInventory)
})
