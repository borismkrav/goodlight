import type { TimelineEntry, TimelineTimeChange } from "../api/timelineTypes.ts"
import { shortestSetupDurationMinutes, spreadSetupResizeOverShots } from "./setupResize.ts"
import { applyTimeChanges, type EditedBlock } from "./timelineRipple.ts"

// The rule that ties a setup block to its shots on the Shoot Day schedule. When a
// setup is on the schedule, each of its shots has a block of its own, and the
// setup's block is exactly as long as those shot blocks together: it starts when
// the first shot starts and ends when the last shot ends. The setup never has a
// length of its own. When the person edits a shot, the setup follows. Moving the
// setup moves its shots by the same amount. Dragging one of its edges changes the
// lengths of its shots in equal shares (`setupResize.ts`).
//
// This file turns one edit into the complete list of changes that keeps that rule
// true, so the chart can draw the result while the pointer is still down and the
// screen can send the whole batch at once. It mirrors the server's
// `planner.fit_setup_blocks_to_shot_blocks`, which makes the same rule hold if a
// request ever arrives incomplete. It sends nothing itself.
//
// A shot block belongs to a setup block when the shot's creative setup (from the
// Shot List) is the setup the block stands for. A shot in no setup has a block of
// its own that no setup follows.

type ShotSetupIdByShotId = ReadonlyMap<string, string | null>

function isActive(entry: TimelineEntry): boolean {
  return entry.timeline_status !== "removed"
}

// True for a setup block that is on the schedule. A suggested setup block (Claude
// proposed it and the person has not answered) has no shot blocks yet.
function isAcceptedSetupBlock(entry: TimelineEntry): boolean {
  return entry.entry_kind === "shot_setup" && entry.timeline_status === "accepted"
}

// The shot blocks that belong to a setup block, in no particular order. Empty for
// anything that is not an accepted setup block.
export function findShotBlocksOfSetupBlock(
  setupBlock: TimelineEntry,
  entries: TimelineEntry[],
  shotSetupIdByShotId: ShotSetupIdByShotId,
): TimelineEntry[] {
  if (!isAcceptedSetupBlock(setupBlock)) {
    return []
  }
  return entries.filter(
    (entry) =>
      entry.entry_kind === "shot" &&
      isActive(entry) &&
      entry.shot_id !== null &&
      shotSetupIdByShotId.get(entry.shot_id) === setupBlock.shot_setup_id,
  )
}

// True for a setup block that has at least one shot block. Its length comes from
// the shots, so the form does not offer an end time. Dragging an edge on the chart
// still works: it changes the shots' lengths.
export function isSetupBlockWithShots(
  entry: TimelineEntry,
  entries: TimelineEntry[],
  shotSetupIdByShotId: ShotSetupIdByShotId,
): boolean {
  return findShotBlocksOfSetupBlock(entry, entries, shotSetupIdByShotId).length > 0
}

// True for a shot block whose setup is on the schedule. It stays in the row of
// its setup and cannot be unscheduled on its own: the person takes the whole
// setup off the schedule, or removes the shot from the setup on the Shot List.
export function isShotBlockOfScheduledSetup(
  entry: TimelineEntry,
  entries: TimelineEntry[],
  shotSetupIdByShotId: ShotSetupIdByShotId,
): boolean {
  if (entry.entry_kind !== "shot" || entry.shot_id === null) {
    return false
  }
  const shotSetupId = shotSetupIdByShotId.get(entry.shot_id) ?? null
  if (shotSetupId === null) {
    return false
  }
  return entries.some(
    (candidate) =>
      isAcceptedSetupBlock(candidate) && candidate.shot_setup_id === shotSetupId,
  )
}

// First step: a setup block that is changed takes its shot blocks with it. When
// the setup only moved (its length is what it was), the shots shift by the same
// amount. When its length changed, the shots share the change equally and stay in
// order from the setup's new start (`spreadSetupResizeOverShots`). A shot block
// that is already in the batch (a ripple moved it) keeps the change it has.
function addShotChangesOfChangedSetups(
  entries: TimelineEntry[],
  timeChanges: TimelineTimeChange[],
  shotSetupIdByShotId: ShotSetupIdByShotId,
): TimelineTimeChange[] {
  const changedEntryIds = new Set(timeChanges.map((change) => change.timeline_entry_id))
  const entryById = new Map(entries.map((entry) => [entry.timeline_entry_id, entry]))
  const completedChanges: TimelineTimeChange[] = []
  const followingShotChanges: TimelineTimeChange[] = []
  for (const change of timeChanges) {
    const storedEntry = entryById.get(change.timeline_entry_id)
    const shotBlocks =
      storedEntry === undefined ? [] : findShotBlocksOfSetupBlock(storedEntry, entries, shotSetupIdByShotId)
    if (storedEntry === undefined || shotBlocks.length === 0) {
      completedChanges.push(change)
      continue
    }
    const storedDurationMinutes = storedEntry.end_minute_of_shoot_day - storedEntry.start_minute_of_shoot_day
    const changedDurationMinutes = change.end_minute_of_shoot_day - change.start_minute_of_shoot_day
    const isResized = changedDurationMinutes !== storedDurationMinutes
    const movedByMinutes = change.start_minute_of_shoot_day - storedEntry.start_minute_of_shoot_day
    const shotChanges = isResized
      ? spreadSetupResizeOverShots({
          storedSetupBlock: storedEntry,
          shotBlocks,
          newStartMinute: change.start_minute_of_shoot_day,
          newEndMinute: change.end_minute_of_shoot_day,
        })
      : shotBlocks.map((shotBlock) => ({
          timeline_entry_id: shotBlock.timeline_entry_id,
          start_minute_of_shoot_day: shotBlock.start_minute_of_shoot_day + movedByMinutes,
          end_minute_of_shoot_day: shotBlock.end_minute_of_shoot_day + movedByMinutes,
        }))
    completedChanges.push(
      isResized ? change : { ...change, end_minute_of_shoot_day: storedEntry.end_minute_of_shoot_day + movedByMinutes },
    )
    for (const shotChange of shotChanges) {
      if (!changedEntryIds.has(shotChange.timeline_entry_id)) {
        followingShotChanges.push(shotChange)
      }
    }
  }
  return [...completedChanges, ...followingShotChanges]
}

// Second step: after the shots have their new times, each setup block is set to
// start at its earliest shot and end at its latest. Only a setup block that
// differs from that gets a change.
function buildSetupBlockFitChanges(
  entries: TimelineEntry[],
  shotSetupIdByShotId: ShotSetupIdByShotId,
): TimelineTimeChange[] {
  const fitChanges: TimelineTimeChange[] = []
  for (const setupBlock of entries.filter((entry) => isActive(entry))) {
    const shotBlocks = findShotBlocksOfSetupBlock(setupBlock, entries, shotSetupIdByShotId)
    if (shotBlocks.length === 0) {
      continue
    }
    const earliestStartMinute = Math.min(...shotBlocks.map((shotBlock) => shotBlock.start_minute_of_shoot_day))
    const latestEndMinute = Math.max(...shotBlocks.map((shotBlock) => shotBlock.end_minute_of_shoot_day))
    if (
      earliestStartMinute !== setupBlock.start_minute_of_shoot_day ||
      latestEndMinute !== setupBlock.end_minute_of_shoot_day
    ) {
      fitChanges.push({
        timeline_entry_id: setupBlock.timeline_entry_id,
        start_minute_of_shoot_day: earliestStartMinute,
        end_minute_of_shoot_day: latestEndMinute,
      })
    }
  }
  return fitChanges
}

// The complete batch for an edit: the changes the caller worked out (the edited
// block and any ripple), plus the shots that follow a moved or resized setup, plus the
// setup blocks that grow or shrink to fit their shots. `entries` are the blocks as
// they are stored now. Drawing the batch (`applyTimeChanges`) and sending it both
// use this result, so the preview is exactly what is saved.
export function completeSetupChanges(
  entries: TimelineEntry[],
  timeChanges: TimelineTimeChange[],
  shotSetupIdByShotId: ShotSetupIdByShotId,
): TimelineTimeChange[] {
  const changesWithMovedShots = addShotChangesOfChangedSetups(entries, timeChanges, shotSetupIdByShotId)
  const entriesAfterChanges = applyTimeChanges(entries, changesWithMovedShots)
  const fitChanges = buildSetupBlockFitChanges(entriesAfterChanges, shotSetupIdByShotId)
  const fitEntryIds = new Set(fitChanges.map((change) => change.timeline_entry_id))
  const changesWithoutFittedSetups = changesWithMovedShots.filter((change) => !fitEntryIds.has(change.timeline_entry_id))
  return [...changesWithoutFittedSetups, ...fitChanges]
}

// Stops a setup block's drag at the shortest length its shots allow. Dragging an
// edge in further would need a shot to go under the shortest shot length, so the
// edge stays where the shots are all at that length. Call it before working out the
// ripple, so the ripple follows the length the setup really gets. A block that is
// not a setup with shots, or an edit that does not shorten it, is returned as it is.
//
// Two shapes of edit are told apart by which edges moved from the stored block:
// - Only one edge moved (the other stayed put): that edge is stopped.
// - Both edges moved by the same amount in opposite directions (a resize from the
//   center, with Command held): both are stopped, each by the same amount, so the
//   middle of the block stays where it was. When the room left is an odd number of
//   minutes, the block stops one minute above the shortest.
export function limitSetupResizeToShots(
  entries: TimelineEntry[],
  editedBlock: EditedBlock,
  shotSetupIdByShotId: ShotSetupIdByShotId,
): EditedBlock {
  const storedBlock = entries.find((entry) => entry.timeline_entry_id === editedBlock.timelineEntryId)
  if (storedBlock === undefined) {
    return editedBlock
  }
  const shotBlocks = findShotBlocksOfSetupBlock(storedBlock, entries, shotSetupIdByShotId)
  if (shotBlocks.length === 0) {
    return editedBlock
  }
  const shortestDurationMinutes = shortestSetupDurationMinutes(storedBlock, shotBlocks)
  if (editedBlock.endMinute - editedBlock.startMinute >= shortestDurationMinutes) {
    return editedBlock
  }
  const startMovedByMinutes = editedBlock.startMinute - storedBlock.start_minute_of_shoot_day
  const endMovedByMinutes = editedBlock.endMinute - storedBlock.end_minute_of_shoot_day
  const isResizedFromCenter = startMovedByMinutes !== 0 && startMovedByMinutes === -endMovedByMinutes
  if (isResizedFromCenter) {
    const storedDurationMinutes = storedBlock.end_minute_of_shoot_day - storedBlock.start_minute_of_shoot_day
    const shrinkEachEdgeMinutes = Math.floor((storedDurationMinutes - shortestDurationMinutes) / 2)
    return {
      ...editedBlock,
      startMinute: storedBlock.start_minute_of_shoot_day + shrinkEachEdgeMinutes,
      endMinute: storedBlock.end_minute_of_shoot_day - shrinkEachEdgeMinutes,
    }
  }
  const isOnlyStartEdgeMoved = endMovedByMinutes === 0 && startMovedByMinutes !== 0
  return isOnlyStartEdgeMoved
    ? { ...editedBlock, startMinute: editedBlock.endMinute - shortestDurationMinutes }
    : { ...editedBlock, endMinute: editedBlock.startMinute + shortestDurationMinutes }
}
