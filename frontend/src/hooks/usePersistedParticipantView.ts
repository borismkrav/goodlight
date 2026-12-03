import { useState } from "react"
import type { ParticipantView } from "../components/participants/ParticipantViewToggle.tsx"

const PARTICIPANT_VIEW_STORAGE_KEY = "participantView"
const DEFAULT_PARTICIPANT_VIEW: ParticipantView = "cards"

function readStoredParticipantView(): ParticipantView {
  if (typeof window === "undefined") {
    return DEFAULT_PARTICIPANT_VIEW
  }
  try {
    const storedText = window.localStorage.getItem(PARTICIPANT_VIEW_STORAGE_KEY)
    return storedText === "list" || storedText === "cards" ? storedText : DEFAULT_PARTICIPANT_VIEW
  } catch {
    return DEFAULT_PARTICIPANT_VIEW
  }
}

function storeParticipantView(participantView: ParticipantView): void {
  if (typeof window === "undefined") {
    return
  }
  try {
    window.localStorage.setItem(PARTICIPANT_VIEW_STORAGE_KEY, participantView)
  } catch {
    // The choice still applies for this visit when storage is blocked.
  }
}

// Remembers whether the Contacts page shows its contacts as a list or as cards,
// across reloads. It is a preference of the person, so `localStorage` keeps it:
// the page is mounted again every time the person comes back to it, and
// component state alone would forget the choice. A stored value that is neither
// "list" nor "cards" falls back to the cards.
export function usePersistedParticipantView() {
  const [participantView, setParticipantView] = useState<ParticipantView>(readStoredParticipantView)

  function changeParticipantView(nextParticipantView: ParticipantView): void {
    setParticipantView(nextParticipantView)
    storeParticipantView(nextParticipantView)
  }

  return { participantView, changeParticipantView }
}
