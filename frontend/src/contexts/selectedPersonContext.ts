import { createContext, useContext } from "react"
import type { Person } from "../api/types.ts"

type SelectedPersonContextValue = {
  person: Person
  // Swaps in the person a save returned, so every screen that shows the
  // name, level, or genres updates at once without loading the person again.
  replaceSelectedPerson: (updatedPerson: Person) => void
}

// The person who is signed in on this browser. `RequirePerson` loads the person
// once and provides it here, so the sidebar, the session, and the settings page
// read the same `Person` object and cannot show different names or avatars.
// The settings page calls `replaceSelectedPerson` after a save.
export const SelectedPersonContext = createContext<SelectedPersonContextValue | null>(null)

function useSelectedPersonContext(): SelectedPersonContextValue {
  const selectedPersonContext = useContext(SelectedPersonContext)
  if (selectedPersonContext === null) {
    throw new Error("useSelectedPerson must be used inside RequirePerson.")
  }
  return selectedPersonContext
}

export function useSelectedPerson(): Person {
  return useSelectedPersonContext().person
}

export function useReplaceSelectedPerson(): (updatedPerson: Person) => void {
  return useSelectedPersonContext().replaceSelectedPerson
}
