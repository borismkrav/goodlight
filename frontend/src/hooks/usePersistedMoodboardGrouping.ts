import { useState } from "react"
import type { MoodboardGrouping } from "../components/plans/moodboard/MoodboardGroupingToggle.tsx"

const moodboardGroupingStorageKey = "moodboardGrouping"
const DEFAULT_MOODBOARD_GROUPING: MoodboardGrouping = "folders"

function readStoredMoodboardGrouping(): MoodboardGrouping {
  try {
    const storedText = window.localStorage.getItem(moodboardGroupingStorageKey)
    return storedText === "folders" || storedText === "flat" ? storedText : DEFAULT_MOODBOARD_GROUPING
  } catch {
    return DEFAULT_MOODBOARD_GROUPING
  }
}

function storeMoodboardGrouping(moodboardGrouping: MoodboardGrouping): void {
  try {
    window.localStorage.setItem(moodboardGroupingStorageKey, moodboardGrouping)
  } catch {
    // The choice still applies for this visit when storage is blocked.
  }
}

// Remembers whether the Moodboard tab shows its pictures in folders or as one
// flat run, across reloads. Like `usePersistedMoodboardView`, one choice covers
// the Moodboard tab of every plan, because it is a preference of the person. A
// stored value that is neither "folders" nor "flat" falls back to the folders.
// This is the choice only: a board with no folders is always drawn flat, which
// the tab decides, so the choice is not overwritten while the board has no folders.
export function usePersistedMoodboardGrouping() {
  const [moodboardGrouping, setMoodboardGrouping] = useState<MoodboardGrouping>(readStoredMoodboardGrouping)

  function changeMoodboardGrouping(nextMoodboardGrouping: MoodboardGrouping): void {
    setMoodboardGrouping(nextMoodboardGrouping)
    storeMoodboardGrouping(nextMoodboardGrouping)
  }

  return { moodboardGrouping, changeMoodboardGrouping }
}
