import { useSyncExternalStore } from "react"
import { errorText } from "../api/apiClient.ts"
import { savePinterestPin } from "../api/pinterestClient.ts"
import type { PinterestPin } from "../api/pinterestTypes.ts"
import type { PlanReference } from "../api/planReferenceTypes.ts"
import { createChangeNotifier } from "../changeNotifier.ts"
import { notifyPlanContentChanged } from "../planContentChanges.ts"

// A pin the server is downloading and storing on a plan's mood board right now.
export type PendingPinSave = {
  planId: string
  pin: PinterestPin
  planReferenceFolderId: string | null
}

// Saving a pin takes a second or two: the server downloads the picture from
// Pinterest and shrinks it. Two places start a save (the Pinterest panel's
// right-click menu and a drop on the Moodboard tab) and two places show it (the
// panel's tile and the Moodboard tab's "Saving…" tile), and the person may leave
// the tab before the save ends. So the saves in progress are kept here, outside
// any component, and a component reads them with `usePendingPinSaves`.
let pendingPinSaves: PendingPinSave[] = []
const pendingPinSaveNotifier = createChangeNotifier()

function replacePendingPinSaves(nextPendingPinSaves: PendingPinSave[]): void {
  pendingPinSaves = nextPendingPinSaves
  pendingPinSaveNotifier.notify()
}

function isSameSave(first: PendingPinSave, second: PendingPinSave): boolean {
  return first.planId === second.planId && first.pin.pin_id === second.pin.pin_id
}

// The saves in progress, for every plan. A component filters this to its own
// plan: the list is returned as it is stored, because a new array on every
// read would make React think the saves changed on every render.
export function usePendingPinSaves(): PendingPinSave[] {
  return useSyncExternalStore(pendingPinSaveNotifier.subscribe, () => pendingPinSaves)
}

// How a save ended: it worked (`savedReference` is the new mood board picture,
// which Undo deletes), it failed with a sentence to show, or it was not started
// because the same pin is already being saved to the same plan.
export type PinSaveOutcome =
  | { kind: "saved"; savedReference: PlanReference }
  | { kind: "failed"; failureMessage: string }
  | { kind: "already-saving" }

// Saves the pin on the plan's mood board and says how it ended. A pin that is
// already being saved to the plan is not started a second time, so a double drop
// makes one reference. When the save ends, the plan's rows are loaded again so the
// Moodboard tab and its count chip show the new picture, whichever tab the person is on.
export async function savePinToMoodboard(newSave: PendingPinSave): Promise<PinSaveOutcome> {
  if (pendingPinSaves.some((pendingSave) => isSameSave(pendingSave, newSave))) {
    return { kind: "already-saving" }
  }
  replacePendingPinSaves([...pendingPinSaves, newSave])
  try {
    const savedReference = await savePinterestPin(newSave.planId, newSave.pin, newSave.planReferenceFolderId)
    return { kind: "saved", savedReference }
  } catch (error: unknown) {
    return { kind: "failed", failureMessage: errorText(error, "The picture could not be saved.") }
  } finally {
    replacePendingPinSaves(pendingPinSaves.filter((pendingSave) => pendingSave !== newSave))
    notifyPlanContentChanged({ planId: newSave.planId, changedContentKinds: ["references"] })
  }
}
