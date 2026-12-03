// The tabs of a plan page (Kit, Shots, Day, Mood, Notes, People) each load their
// own rows, and a tab's count chip in the tab bar loads them too. Each of those
// loads names the kind of row it reads (`PlanContentKind`). A change names the
// kinds it touched (`notifyPlanContentChanged`), and only the loads of those
// kinds run again. Without the kind, a tag edit on the Moodboard tab would make
// the notes, people, shots, schedule and kit load again too, though none of them
// changed.
//
// Claude changes rows from the session panel, through its tools, and the page
// cannot know which ones, so after every session reply in a plan's session the
// panel names every kind (`ALL_PLAN_CONTENT_KINDS`). A change made on a tab names
// its own kind, so the tab's count chip follows the tab.

import { useEffect, useState } from "react"
import { errorText, isRequestCancelled } from "./api/apiClient.ts"
import { failedChangeMessageOf } from "./api/failedChangeMessage.ts"
import { createChangeNotifier } from "./changeNotifier.ts"

// A kind of row a plan page loads. `references` covers the mood board's
// pictures and its folders, and `gear` covers the kit list and the owned gear
// the Add item form offers.
export type PlanContentKind = "references" | "notes" | "participants" | "shots" | "timeline" | "gear"

export const ALL_PLAN_CONTENT_KINDS: readonly PlanContentKind[] = [
  "references",
  "notes",
  "participants",
  "shots",
  "timeline",
  "gear",
]

// A change of the shoot date, time or place gives the plan a new time window.
// The server clears the time of every shot outside it and moves the schedule's
// blocks, so the shots and the schedule load again.
export const CONTENT_KINDS_CHANGED_BY_SHOOT_SCHEDULE: readonly PlanContentKind[] = ["shots", "timeline"]

// The rows the server changes by itself when rows of another kind change. A
// setup's block on the schedule spans the setup's shots, and a shot's block
// carries its title, so a shot change changes the schedule. Taking an item off
// the kit list takes it off every shot that planned it, so a kit change changes
// the shots. This list is the one place that knows these links: a caller names
// only the kind it changed.
const KINDS_ALSO_CHANGED_BY_SERVER: Record<PlanContentKind, readonly PlanContentKind[]> = {
  references: [],
  notes: [],
  participants: [],
  shots: ["timeline"],
  timeline: [],
  gear: ["shots"],
}

// Every kind a change touches: the kinds it names and the kinds the server
// changes because of them.
function withKindsAlsoChangedByServer(changedContentKinds: readonly PlanContentKind[]): Set<PlanContentKind> {
  const allChangedKinds = new Set(changedContentKinds)
  for (const changedKind of changedContentKinds) {
    for (const alsoChangedKind of KINDS_ALSO_CHANGED_BY_SERVER[changedKind]) {
      allChangedKinds.add(alsoChangedKind)
    }
  }
  return allChangedKinds
}

// The plan whose rows changed, and every kind of row that changed in it.
type PlanContentChange = { planId: string; changedContentKinds: Set<PlanContentKind> }

const planContentChangeNotifier = createChangeNotifier<PlanContentChange>()

export const subscribeToPlanContentChanges = planContentChangeNotifier.subscribe

// Row loads that are running now, by the route function that loads them and
// then by plan id. A tab, its count chip in the tab bar and the Overview often
// ask for the same rows of the same plan at the same moment (opening a plan,
// or the reload after a session reply); they then share one request instead of
// each sending its own. `contentKind` lets a change drop only the loads of the
// kinds it touched.
type RowLoader = (planId: string, signal: AbortSignal) => Promise<unknown>
type RunningLoadsOfOneLoader = { contentKind: PlanContentKind; loadsByPlanId: Map<string, Promise<unknown>> }
const runningRowLoads = new Map<RowLoader, RunningLoadsOfOneLoader>()

// Starts loading one kind of row of a plan, or joins the load of the same rows
// that is already running. The shared request is not cancelled when one caller
// goes away, because another caller may still wait for it; each caller ignores
// the answer once it no longer needs it.
function loadRowsSharedWithRunningLoad<Rows>(
  planId: string,
  contentKind: PlanContentKind,
  loadRows: (planId: string, signal: AbortSignal) => Promise<Rows>,
): Promise<Rows> {
  let runningLoadsOfThisLoader = runningRowLoads.get(loadRows)
  if (runningLoadsOfThisLoader === undefined) {
    runningLoadsOfThisLoader = { contentKind, loadsByPlanId: new Map() }
    runningRowLoads.set(loadRows, runningLoadsOfThisLoader)
  }
  const loadsByPlanId = runningLoadsOfThisLoader.loadsByPlanId
  const runningLoad = loadsByPlanId.get(planId)
  if (runningLoad !== undefined) {
    return runningLoad as Promise<Rows>
  }
  const startedLoad = loadRows(planId, new AbortController().signal).finally(() => {
    if (loadsByPlanId.get(planId) === startedLoad) {
      loadsByPlanId.delete(planId)
    }
  })
  loadsByPlanId.set(planId, startedLoad)
  return startedLoad
}

// Rows of the plan changed: the kinds in `changedContentKinds`, and the kinds
// the server changes because of them (`KINDS_ALSO_CHANGED_BY_SERVER`). A load
// of a changed kind that started before the change may carry the old rows, so
// it is no longer shared: the reloads this triggers start fresh requests.
export function notifyPlanContentChanged({
  planId,
  changedContentKinds,
}: {
  planId: string
  changedContentKinds: readonly PlanContentKind[]
}): void {
  const allChangedKinds = withKindsAlsoChangedByServer(changedContentKinds)
  for (const runningLoadsOfThisLoader of runningRowLoads.values()) {
    if (allChangedKinds.has(runningLoadsOfThisLoader.contentKind)) {
      runningLoadsOfThisLoader.loadsByPlanId.delete(planId)
    }
  }
  planContentChangeNotifier.notify({ planId, changedContentKinds: allChangedKinds })
}

// Loads one kind of row of a plan, and again whenever rows of that kind change.
// `content` is null until the first load ends. `setContent` lets a caller show
// a change before the reload brings it back. `loadRows` must be the same
// function on every render, such as a route function from `api`. Callers that
// load the same rows of the same plan at the same time share one request
// (`loadRowsSharedWithRunningLoad`).
export function useLoadedPlanContent<Rows>(
  planId: string,
  contentKind: PlanContentKind,
  loadRows: (planId: string, signal: AbortSignal) => Promise<Rows>,
  loadFailureMessage: string,
) {
  const [content, setContent] = useState<Rows | null>(null)
  const [loadErrorMessage, setLoadErrorMessage] = useState<string | null>(null)
  const [loadGeneration, setLoadGeneration] = useState(0)

  useEffect(() => {
    return subscribeToPlanContentChanges((planContentChange) => {
      const isThisContentChanged =
        planContentChange.planId === planId && planContentChange.changedContentKinds.has(contentKind)
      if (isThisContentChanged) {
        setLoadGeneration((generation) => generation + 1)
      }
    })
  }, [planId, contentKind])

  useEffect(() => {
    let isAnswerStillWanted = true
    loadRowsSharedWithRunningLoad(planId, contentKind, loadRows)
      .then((loadedRows) => {
        if (isAnswerStillWanted) {
          setContent(loadedRows)
          setLoadErrorMessage(null)
        }
      })
      .catch((error: unknown) => {
        if (isAnswerStillWanted && !isRequestCancelled(error)) {
          setLoadErrorMessage(errorText(error, loadFailureMessage))
        }
      })
    return () => {
      isAnswerStillWanted = false
    }
  }, [planId, contentKind, loadRows, loadFailureMessage, loadGeneration])

  return { content, setContent, loadErrorMessage }
}

// Runs a change to one kind of a plan's rows and keeps the error of the last
// failure. After every change, failed or not, it notifies for `contentKind`, so
// the tab and the tab bar's count load those rows again: a refused change
// usually means the list on screen is old. `runChange` resolves to whether the change worked, so a form can stay
// open when it did not. When the server never answered (the connection is
// down), the failure sentence says what was lost and why
// (`failedChangeMessageOf`). `onFailure` receives that sentence, for a change
// whose control can be out of sight, such as a status tick far down a long list:
// the caller shows it somewhere the person will see it.
export function usePlanContentChange(planId: string, contentKind: PlanContentKind) {
  const [actionErrorMessage, setActionErrorMessage] = useState<string | null>(null)

  async function runChange(
    change: () => Promise<unknown>,
    fallbackMessage: string,
    onFailure?: (failureMessage: string) => void,
  ): Promise<boolean> {
    setActionErrorMessage(null)
    try {
      await change()
      return true
    } catch (error: unknown) {
      const failureMessage = failedChangeMessageOf({ error, fallbackMessage })
      setActionErrorMessage(failureMessage)
      onFailure?.(failureMessage)
      return false
    } finally {
      notifyPlanContentChanged({ planId, changedContentKinds: [contentKind] })
    }
  }

  return { actionErrorMessage, runChange }
}
