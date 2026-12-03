import { useState } from "react"

// Remembers which items of a list the person has toggled, by id, such as the
// shot cards that are open or the setups that are collapsed. Every item starts
// untoggled.
//
// The ids live in the tab that draws the list, not in each card. A dragged shot
// is drawn again under its new setup, and a card's own state would be lost when
// that happens; the tab's state is not. It is not written to `localStorage`,
// because which card is open is only useful for the visit.
export function useToggledIds() {
  const [toggledIds, setToggledIds] = useState<ReadonlySet<string>>(() => new Set())

  function isToggled(itemId: string): boolean {
    return toggledIds.has(itemId)
  }

  function toggleItem(itemId: string): void {
    const nextToggledIds = new Set(toggledIds)
    if (nextToggledIds.has(itemId)) {
      nextToggledIds.delete(itemId)
    } else {
      nextToggledIds.add(itemId)
    }
    setToggledIds(nextToggledIds)
  }

  // Replaces the toggled items with exactly `itemIds`, so a "toggle all" button
  // can toggle every item at once or untoggle them all with an empty list.
  function replaceToggledItems(itemIds: string[]): void {
    setToggledIds(new Set(itemIds))
  }

  return { toggledIds, isToggled, toggleItem, replaceToggledItems }
}
