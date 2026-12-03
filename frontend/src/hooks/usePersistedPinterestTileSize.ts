import { useState } from "react"
import {
  DEFAULT_PINTEREST_TILE_SIZE,
  isPinterestTileSize,
  type PinterestTileSize,
} from "../moodboard/pinterestLayout.ts"

const pinterestTileSizeStorageKey = "pinterestTileSize"

function readStoredPinterestTileSize(): PinterestTileSize {
  try {
    const storedText = window.localStorage.getItem(pinterestTileSizeStorageKey)
    return isPinterestTileSize(storedText) ? storedText : DEFAULT_PINTEREST_TILE_SIZE
  } catch {
    return DEFAULT_PINTEREST_TILE_SIZE
  }
}

function storePinterestTileSize(pinterestTileSize: PinterestTileSize): void {
  try {
    window.localStorage.setItem(pinterestTileSizeStorageKey, pinterestTileSize)
  } catch {
    // The choice still applies for this visit when storage is blocked.
  }
}

// Remembers how big the pictures of the Pinterest panel are drawn (small, medium or
// large), across reloads. Like `usePersistedMoodboardView`, it is a preference of the
// person, so one choice covers every plan. The Pinterest panel unmounts when the person
// leaves the drawer's tab, so component state alone would forget it; `localStorage`
// keeps it. A stored value that is not a tile size falls back to small.
export function usePersistedPinterestTileSize() {
  const [pinterestTileSize, setPinterestTileSize] = useState<PinterestTileSize>(readStoredPinterestTileSize)

  function changePinterestTileSize(nextPinterestTileSize: PinterestTileSize): void {
    setPinterestTileSize(nextPinterestTileSize)
    storePinterestTileSize(nextPinterestTileSize)
  }

  return { pinterestTileSize, changePinterestTileSize }
}
