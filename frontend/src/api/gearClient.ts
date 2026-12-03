import { apiClient } from "./apiClient.ts"
import type { GearInventory, OwnedGearUsage } from "./types.ts"

// One function per gear route. The Gear page calls these and never touches
// Axios. Every change returns the whole inventory, so the page redraws every
// card from one reply. Adding gear happens in a session, through `sessionClient.ts`.

export async function getGearInventory(): Promise<GearInventory> {
  const response = await apiClient.get<GearInventory>("/gear/inventory")
  return response.data
}

// Make Default (`true`) or Remove Default (`false`). Making an item the
// default clears the old default of the same gear type.
export async function setGearDefault(itemId: string, isDefault: boolean): Promise<GearInventory> {
  const response = await apiClient.post<GearInventory>(`/gear/items/${itemId}/default`, {
    is_default: isDefault,
  })
  return response.data
}

// The plans and shots that use the item, read before an archive so the person
// can be told what the archive will remove the item from.
export async function getGearUsage(itemId: string): Promise<OwnedGearUsage> {
  const response = await apiClient.get<OwnedGearUsage>(`/gear/items/${itemId}/usage`)
  return response.data
}

// Archive (`true`) or Unarchive (`false`). Archiving also clears the default,
// and removes the item from the kit list of every plan and from every shot
// that uses it.
export async function setGearArchived(itemId: string, isArchived: boolean): Promise<GearInventory> {
  const response = await apiClient.post<GearInventory>(`/gear/items/${itemId}/archive`, {
    is_archived: isArchived,
  })
  return response.data
}
