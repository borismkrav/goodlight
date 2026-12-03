import type { Shot, ShotSetup } from "../api/shotTypes.ts"
import type { TimelineEntry } from "../api/timelineTypes.ts"

// How the Shoot Day words a block: an activity by its title, a shot block by the
// shot's title, and a setup block by the setup's name. A shot or setup block
// stores no name of its own, so the name always follows what the person typed on
// the Shots tab. A block whose shot or setup has been removed from the list is
// worded plainly instead of being left blank.
export function buildEntryNamer(shots: Shot[], setups: ShotSetup[]): (entry: TimelineEntry) => string {
  const shotTitleById = new Map(shots.map((shot) => [shot.shot_id, shot.title]))
  const setupNameById = new Map(setups.map((setup) => [setup.shot_setup_id, setup.setup_name]))
  return (entry) => {
    if (entry.shot_id !== null) {
      return shotTitleById.get(entry.shot_id) ?? "a shot that is no longer on the list"
    }
    if (entry.shot_setup_id !== null) {
      return setupNameById.get(entry.shot_setup_id) ?? "a setup that no longer exists"
    }
    return entry.title ?? "an unnamed block"
  }
}

// Which creative setup each shot belongs to. The chart reads it to tell a shot
// block inside its own setup block from a block that sticks out.
export function buildShotSetupIdByShotId(shots: Shot[]): Map<string, string | null> {
  return new Map(shots.map((shot) => [shot.shot_id, shot.shot_setup_id]))
}
