import type { TimelineEntry, TimelineTimeChange } from "../api/timelineTypes.ts"
import { MINUTES_IN_SCHEDULE, SHORTEST_SHOT_BLOCK_MINUTES } from "./scheduleMinutes.ts"

// The rule for resizing a setup block that holds shots on the Shoot Day schedule.
// A setup block is as long as its shots (`setupBlockFit.ts`), so when the person
// drags one of its edges the shots take over the change: every shot gets the same
// share of the minutes added or removed. Stretching a setup of 3 shots by 6
// minutes makes each shot 2 minutes longer. Shrinking it by 6 minutes makes each
// shot 2 minutes shorter.
//
// A shot is never made shorter than `SHORTEST_SHOT_BLOCK_MINUTES`, and a shot that
// is already that short is left out of a shrink. The minutes it could not give go
// to the shots that still can, again in equal shares. When every shot is at the
// shortest, the setup cannot shrink any further.
//
// Shot times are whole minutes, so a change that does not divide evenly leaves a
// few minutes over. Each leftover minute goes to one shot, the first shots first,
// so shots never differ by more than 1 minute in how much they changed (apart
// from the ones that hit the shortest length).
//
// The shots stay in order, and the gap between two shots stays what it was. The
// first shot starts where the setup now starts.
//
// With Command held, a setup is resized from its center: both edges move by the
// same amount in opposite directions (`mirrorEdgeAroundCenter`). The setup's length
// then changes by twice that amount, and the shots share the whole change.

function durationMinutesOf(entry: TimelineEntry): number {
  return entry.end_minute_of_shoot_day - entry.start_minute_of_shoot_day
}

// The shot blocks from the earliest start to the latest, so "first shot" means the
// first on the chart. Two shots that start together keep a fixed order by id.
function sortShotBlocksByStart(shotBlocks: TimelineEntry[]): TimelineEntry[] {
  return [...shotBlocks].sort(
    (firstShot, secondShot) =>
      firstShot.start_minute_of_shoot_day - secondShot.start_minute_of_shoot_day ||
      firstShot.timeline_entry_id.localeCompare(secondShot.timeline_entry_id),
  )
}

// Adds `addedMinutes` to the shot lengths, one equal share each. Leftover minutes
// go one each to the first shots.
function lengthenDurationsEqually(durationsMinutes: number[], addedMinutes: number): number[] {
  const wholeShareMinutes = Math.floor(addedMinutes / durationsMinutes.length)
  const leftoverMinutes = addedMinutes - wholeShareMinutes * durationsMinutes.length
  return durationsMinutes.map(
    (durationMinutes, shotIndex) => durationMinutes + wholeShareMinutes + (shotIndex < leftoverMinutes ? 1 : 0),
  )
}

// Takes `removedMinutes` off the shot lengths, one equal share each, without
// taking any shot below the shortest length. A shot that reaches the shortest
// length drops out of the next round, and the minutes it could not give are shared
// by the shots that are left. Stops early when no shot can give any more.
function shortenDurationsEqually(durationsMinutes: number[], removedMinutes: number): number[] {
  const newDurationsMinutes = [...durationsMinutes]
  let minutesLeftToRemove = removedMinutes
  while (minutesLeftToRemove > 0) {
    const shrinkableShotIndexes = newDurationsMinutes.flatMap((durationMinutes, shotIndex) =>
      durationMinutes > SHORTEST_SHOT_BLOCK_MINUTES ? [shotIndex] : [],
    )
    if (shrinkableShotIndexes.length === 0) {
      break
    }
    const wholeShareMinutes = Math.floor(minutesLeftToRemove / shrinkableShotIndexes.length)
    if (wholeShareMinutes === 0) {
      // Fewer minutes are left than shots that can give: one minute each from
      // the first shots.
      for (const shotIndex of shrinkableShotIndexes.slice(0, minutesLeftToRemove)) {
        newDurationsMinutes[shotIndex] -= 1
      }
      break
    }
    for (const shotIndex of shrinkableShotIndexes) {
      const removedFromShotMinutes = Math.min(
        wholeShareMinutes,
        newDurationsMinutes[shotIndex] - SHORTEST_SHOT_BLOCK_MINUTES,
      )
      newDurationsMinutes[shotIndex] -= removedFromShotMinutes
      minutesLeftToRemove -= removedFromShotMinutes
    }
  }
  return newDurationsMinutes
}

// The shortest the setup block can be made: its length now, minus every minute its
// shots can still give up. Dragging an edge past this length would need a shot to
// go under the shortest length, so the drag stops here.
export function shortestSetupDurationMinutes(setupBlock: TimelineEntry, shotBlocks: TimelineEntry[]): number {
  const givableMinutes = shotBlocks.reduce(
    (totalMinutes, shotBlock) => totalMinutes + Math.max(0, durationMinutesOf(shotBlock) - SHORTEST_SHOT_BLOCK_MINUTES),
    0,
  )
  return durationMinutesOf(setupBlock) - givableMinutes
}

// The new time of every shot block of a setup whose block goes from
// `storedSetupBlock` to `newStartMinute`–`newEndMinute`. The change in the setup's
// length is shared equally over the shots (see the top of this file), and the
// shots are laid out in order from the setup's new start, each gap kept.
//
// `shotBlocks` must not be empty.
export function spreadSetupResizeOverShots({
  storedSetupBlock,
  shotBlocks,
  newStartMinute,
  newEndMinute,
}: {
  storedSetupBlock: TimelineEntry
  shotBlocks: TimelineEntry[]
  newStartMinute: number
  newEndMinute: number
}): TimelineTimeChange[] {
  const orderedShotBlocks = sortShotBlocksByStart(shotBlocks)
  const durationChangeMinutes = newEndMinute - newStartMinute - durationMinutesOf(storedSetupBlock)
  const storedDurationsMinutes = orderedShotBlocks.map(durationMinutesOf)
  const newDurationsMinutes =
    durationChangeMinutes >= 0
      ? lengthenDurationsEqually(storedDurationsMinutes, durationChangeMinutes)
      : shortenDurationsEqually(storedDurationsMinutes, -durationChangeMinutes)

  const firstShotBlock = orderedShotBlocks[0]
  const firstShotStartMinute =
    newStartMinute + (firstShotBlock.start_minute_of_shoot_day - storedSetupBlock.start_minute_of_shoot_day)
  const shotChanges: TimelineTimeChange[] = []
  orderedShotBlocks.forEach((shotBlock, shotIndex) => {
    let shotStartMinute = firstShotStartMinute
    if (shotIndex > 0) {
      const previousShotBlock = orderedShotBlocks[shotIndex - 1]
      const storedGapMinutes = shotBlock.start_minute_of_shoot_day - previousShotBlock.end_minute_of_shoot_day
      shotStartMinute = shotChanges[shotIndex - 1].end_minute_of_shoot_day + storedGapMinutes
    }
    shotChanges.push({
      timeline_entry_id: shotBlock.timeline_entry_id,
      start_minute_of_shoot_day: shotStartMinute,
      end_minute_of_shoot_day: shotStartMinute + newDurationsMinutes[shotIndex],
    })
  })
  return shotChanges
}

// A setup block resized from its center: the dragged edge goes to `draggedMinute`
// and the opposite edge moves by the same amount the other way, so the block grows
// or shrinks at both ends and its middle stays put. The growth is held inside the
// schedule on both sides, and the block is never made shorter than
// `shortestDurationMinutes`. Both edges move by whole minutes, so when the room
// above the shortest length is an odd number of minutes, the block stops one
// minute above it.
export function mirrorEdgeAroundCenter({
  storedStartMinute,
  storedEndMinute,
  edge,
  draggedMinute,
  shortestDurationMinutes,
}: {
  storedStartMinute: number
  storedEndMinute: number
  edge: "start" | "end"
  draggedMinute: number
  shortestDurationMinutes: number
}): { startMinute: number; endMinute: number } {
  const requestedGrowthMinutes =
    edge === "end" ? draggedMinute - storedEndMinute : storedStartMinute - draggedMinute
  const largestGrowthMinutes = Math.min(storedStartMinute, MINUTES_IN_SCHEDULE - storedEndMinute)
  const largestShrinkMinutes = Math.max(
    0,
    Math.floor((storedEndMinute - storedStartMinute - shortestDurationMinutes) / 2),
  )
  const growthMinutes = Math.min(Math.max(requestedGrowthMinutes, -largestShrinkMinutes), largestGrowthMinutes)
  return { startMinute: storedStartMinute - growthMinutes, endMinute: storedEndMinute + growthMinutes }
}
