import { useOutletContext } from "react-router-dom"
import type { PhotoDisplayMode, Plan } from "../../api/types.ts"

// What `PlanPage` hands to whichever tab is open under it. The plan itself
// and the two buttons that act on it live in `PlanPage`, so every tab reads
// one copy instead of loading the plan again.
export type PlanSectionContext = {
  plan: Plan
  // True from the moment Scout Locations is pressed until the cards are stored.
  isSearchingForLocations: boolean
  // True while a session message is sending, or when the plan is archived or past,
  // because the server rejects a location search then.
  isScoutDisabled: boolean
  // Opens a new session and searches for locations.
  onScoutLocations: () => void
  // False while a message is sending, and on an archived or past plan, which
  // the server rejects a message for. A tab disables its "Ask Claude" button
  // with it.
  canAskClaude: boolean
  // Opens a new session on this plan, titled `sessionName`, and sends it `message`
  // as the person's words. A tab's "Ask Claude" button uses it, so the person
  // does not have to find the session and type the request.
  askClaude: (sessionName: string, message: string) => void
  // Why the last change of the hero photo could not be saved, or null. The
  // Overview shows it under the hero.
  photoDisplayModeErrorMessage: string | null
  // Switches the hero photo between the city, the chosen location, and the
  // default placeholder, and saves the choice on the plan.
  onChangePhotoDisplayMode: (photoDisplayMode: PhotoDisplayMode) => void
  // Upload a picture as the hero image, which also switches the hero to it, and
  // replaces an earlier upload. Resolves when the change is done, whether it
  // worked or not. A failure's sentence is in `photoDisplayModeErrorMessage`.
  onUploadCustomImage: (imageFile: File) => Promise<void>
}

export function usePlanSectionContext(): PlanSectionContext {
  return useOutletContext<PlanSectionContext>()
}
