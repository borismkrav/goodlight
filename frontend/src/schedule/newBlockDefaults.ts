import type { Shot } from "../api/shotTypes.ts"
import { DEFAULT_BLOCK_MINUTES, DEFAULT_SHOT_BLOCK_MINUTES } from "./scheduleMinutes.ts"

// How long a block is when the person drops a shot or a setup on the chart. The
// shot list holds no times, so every shot starts at the same short length and the
// person stretches it on the chart. These match the server's
// `DEFAULT_SHOT_BLOCK_MINUTES` and `DEFAULT_BLOCK_MINUTES`, so the preview the
// person sees while dragging is the length the block gets.

// A setup is dropped together with its shots, one after another, so it is as long
// as all of them added up. A setup with no shots yet has the general default
// length.
export function defaultDurationOfSetupBlock(shotsInSetup: Shot[]): number {
  if (shotsInSetup.length === 0) {
    return DEFAULT_BLOCK_MINUTES
  }
  return shotsInSetup.length * DEFAULT_SHOT_BLOCK_MINUTES
}
