import { useState } from "react"
import type { MoodboardView } from "../components/plans/moodboard/MoodboardViewToggle.tsx"

const moodboardViewStorageKey = "moodboardView"
const DEFAULT_MOODBOARD_VIEW: MoodboardView = "cards"

function readStoredMoodboardView(): MoodboardView {
  if (typeof window === "undefined") {
    return DEFAULT_MOODBOARD_VIEW
  }
  try {
    const storedText = window.localStorage.getItem(moodboardViewStorageKey)
    return storedText === "list" || storedText === "cards" ? storedText : DEFAULT_MOODBOARD_VIEW
  } catch {
    return DEFAULT_MOODBOARD_VIEW
  }
}

function storeMoodboardView(moodboardView: MoodboardView): void {
  if (typeof window === "undefined") {
    return
  }
  try {
    window.localStorage.setItem(moodboardViewStorageKey, moodboardView)
  } catch {
    // The choice still applies for this visit when storage is blocked.
  }
}

// Remembers whether the Moodboard tab shows its pictures as a list or as cards,
// across reloads. One choice covers the Moodboard tab of every plan, because it
// is a preference of the person and not a property of one plan. The tab is
// mounted again each time the person switches plan tabs, so component state
// alone would forget the choice; `localStorage` keeps it. A stored value that
// is neither "list" nor "cards" falls back to the cards.
export function usePersistedMoodboardView() {
  const [moodboardView, setMoodboardView] = useState<MoodboardView>(readStoredMoodboardView)

  function changeMoodboardView(nextMoodboardView: MoodboardView): void {
    setMoodboardView(nextMoodboardView)
    storeMoodboardView(nextMoodboardView)
  }

  return { moodboardView, changeMoodboardView }
}
