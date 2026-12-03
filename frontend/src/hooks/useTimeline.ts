import {
  addTimelineEntry,
  getTimeline,
  setTimelineEntryStatus,
  setTimelineEntryTimes,
  updateTimelineEntry,
} from "../api/timelineClient.ts"
import type {
  NewTimelineEntry,
  TimelineEntryUpdate,
  TimelineStatus,
  TimelineTimeChange,
} from "../api/timelineTypes.ts"
import { useLoadedPlanContent, usePlanContentChange } from "../planContentChanges.ts"
import { applyTimeChanges } from "../schedule/timelineRipple.ts"

const LOAD_FAILURE_MESSAGE = "The schedule could not be loaded."

// The shoot-day schedule of one plan (its blocks), loaded again whenever Claude
// or the page changes it. `timeline` is null while it loads. `loadErrorMessage`
// is set when it could not be read, and `actionErrorMessage` when an add, edit,
// or move failed.
export function useTimeline(planId: string) {
  const {
    content: timeline,
    setContent: setTimeline,
    loadErrorMessage,
  } = useLoadedPlanContent(planId, "timeline", getTimeline, LOAD_FAILURE_MESSAGE)
  const { actionErrorMessage, runChange } = usePlanContentChange(planId, "timeline")

  function createEntry(newEntry: NewTimelineEntry): Promise<boolean> {
    return runChange(() => addTimelineEntry(planId, newEntry), "The block could not be added.")
  }

  function editEntry(timelineEntryId: string, entryUpdate: TimelineEntryUpdate): Promise<boolean> {
    return runChange(
      () => updateTimelineEntry(planId, timelineEntryId, entryUpdate),
      "The block could not be saved.",
    )
  }

  // `removed` unschedules a block. The shot or setup it stood for stays on the
  // shot list.
  function changeEntryStatus(timelineEntryId: string, timelineStatus: TimelineStatus): Promise<boolean> {
    return runChange(
      () => setTimelineEntryStatus(planId, timelineEntryId, timelineStatus),
      "The block could not be changed.",
    )
  }

  // Moves or resizes blocks. The chart shows the new times at once and the batch
  // is sent after, all in one request. If the server refuses it, `runChange`
  // loads the schedule again and the blocks go back to where they were.
  function moveEntries(timeChanges: TimelineTimeChange[]): Promise<boolean> {
    setTimeline((currentTimeline) =>
      currentTimeline === null
        ? currentTimeline
        : { ...currentTimeline, entries: applyTimeChanges(currentTimeline.entries, timeChanges) },
    )
    return runChange(() => setTimelineEntryTimes(planId, timeChanges), "The schedule could not be changed.")
  }

  return {
    timeline,
    timelineEntries: timeline === null ? null : timeline.entries,
    loadErrorMessage,
    actionErrorMessage,
    createEntry,
    editEntry,
    changeEntryStatus,
    moveEntries,
  }
}

// The number the Shoot Day tab's chip shows: the blocks on the schedule, not the
// suggestions still waiting for an answer. Null while it loads, so the chip is
// not drawn with a wrong number.
export function useAcceptedTimelineEntryCount(planId: string): number | null {
  const { content: timeline } = useLoadedPlanContent(planId, "timeline", getTimeline, LOAD_FAILURE_MESSAGE)
  if (timeline === null) {
    return null
  }
  return timeline.entries.filter((entry) => entry.timeline_status === "accepted").length
}
