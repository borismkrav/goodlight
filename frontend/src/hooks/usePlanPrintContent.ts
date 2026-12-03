import { useEffect, useState } from "react"
import { ApiError, errorText, isRequestCancelled } from "../api/apiClient.ts"
import { getPerson } from "../api/personClient.ts"
import { getPlan, getSunChart, getWeatherChart } from "../api/planClient.ts"
import { listPlanGear } from "../api/planGearClient.ts"
import { listPlanParticipants } from "../api/planParticipantClient.ts"
import type { PlanParticipant } from "../api/participantTypes.ts"
import { getPlanNote, listPlanNotes } from "../api/planNoteClient.ts"
import type { PlanNote } from "../api/planNoteTypes.ts"
import type { PlanGear } from "../api/planGearTypes.ts"
import { listPlanReferences, listReferenceFolders } from "../api/planReferenceClient.ts"
import { loadShotList } from "../api/shotClient.ts"
import type { ShotList } from "../api/shotTypes.ts"
import { getShootDay, getTimeline } from "../api/timelineClient.ts"
import type { ShootDay, Timeline } from "../api/timelineTypes.ts"
import type { Person, Plan, SunChart, WeatherChart } from "../api/types.ts"
import type { PrintableSectionKey } from "../components/plans/planSections.ts"
import { buildBoardGroups, type BoardGroup } from "../moodboard/moodboardBoard.ts"
import { forecastOpeningFrom, type ForecastOpening } from "./useWeatherChart.ts"

// What the Light & Weather tab needs, read once so the print page never fetches
// after it says it is ready. Each part is null when the API had nothing to give.
export type PrintedConditions = {
  // Null on a plan with no approved location or no confirmed shoot window.
  sunChart: SunChart | null
  // Null on the same plans, and also while the forecast has not opened yet.
  weatherChart: WeatherChart | null
  // Set instead of `weatherChart` when the shoot is further away than the forecast reaches.
  forecastOpening: ForecastOpening | null
}

// Everything the print page draws. A part is null when no chosen tab needs it,
// so an export of the Notes tab alone does not load the shot list.
export type PlanPrintContent = {
  plan: Plan
  person: Person
  // Loaded for the Shot List, and for the Timeline, which names each block
  // after the shot or the setup it stands for.
  shotList: ShotList | null
  // Loaded for the Kit, and for the Shot List, which names the kit of each shot.
  planGear: PlanGear[] | null
  // Null on a plan with no approved location, whose Timeline is still locked.
  timeline: Timeline | null
  // Null on a plan with no approved location, which has no sun times yet.
  shootDay: ShootDay | null
  conditions: PrintedConditions | null
  boardGroups: BoardGroup[] | null
  // The people on the plan in the order they were added, archived contacts
  // included, because archiving keeps a person on the plans they are already on.
  planParticipants: PlanParticipant[] | null
  // Each note with its full content, newest first, as the Notes rail lists them.
  planNotes: PlanNote[] | null
}

export type PlanPrintContentLoad =
  | { loadStatus: "loading" }
  | { loadStatus: "failed"; errorMessage: string }
  | { loadStatus: "loaded"; planPrintContent: PlanPrintContent }

async function loadNotesWithContent(planId: string, signal: AbortSignal): Promise<PlanNote[]> {
  const planNoteSummaries = await listPlanNotes(planId, signal)
  return Promise.all(
    planNoteSummaries.map((planNoteSummary) => getPlanNote(planId, planNoteSummary.plan_note_id, signal)),
  )
}

async function loadBoardGroups(planId: string, signal: AbortSignal): Promise<BoardGroup[]> {
  const [planReferences, referenceFolders] = await Promise.all([
    listPlanReferences(planId, signal),
    listReferenceFolders(planId, signal),
  ])
  return buildBoardGroups(referenceFolders, planReferences)
}

// The shoot day answers 409 while the plan has no approved location or no
// confirmed shoot window. The Timeline then prints its blocks without the sun times
// rather than failing the whole export.
async function loadShootDayWhenAvailable(planId: string, signal: AbortSignal): Promise<ShootDay | null> {
  try {
    return await getShootDay(planId, signal)
  } catch (error: unknown) {
    if (error instanceof ApiError && error.statusCode === 409) {
      return null
    }
    throw error
  }
}

function isConflict(error: unknown): boolean {
  return error instanceof ApiError && error.statusCode === 409
}

// The sun chart answers 409 while the plan has no approved location or no
// confirmed shoot window. Every tab is ticked by default, so that must leave the
// chart out for the page to explain, not fail the whole export. Any other
// failure still fails the export.
async function loadSunChartWhenAvailable(planId: string, signal: AbortSignal): Promise<SunChart | null> {
  try {
    return await getSunChart(planId, signal)
  } catch (error: unknown) {
    if (isConflict(error)) {
      return null
    }
    throw error
  }
}

// The weather chart answers 409 in the same two cases, and also while the shoot
// is further away than the forecast reaches. That last 409 carries the date the
// forecast opens, which the page prints in place of the chart.
async function loadWeatherWhenAvailable(
  planId: string,
  signal: AbortSignal,
): Promise<Pick<PrintedConditions, "weatherChart" | "forecastOpening">> {
  try {
    return { weatherChart: await getWeatherChart(planId, signal), forecastOpening: null }
  } catch (error: unknown) {
    if (isConflict(error)) {
      return { weatherChart: null, forecastOpening: forecastOpeningFrom(error) }
    }
    throw error
  }
}

async function loadConditionsWhenAvailable(planId: string, signal: AbortSignal): Promise<PrintedConditions> {
  const [sunChart, weather] = await Promise.all([
    loadSunChartWhenAvailable(planId, signal),
    loadWeatherWhenAvailable(planId, signal),
  ])
  return { sunChart, ...weather }
}

async function loadPlanPrintContent(
  planId: string,
  personId: string,
  sectionKeys: PrintableSectionKey[],
  signal: AbortSignal,
): Promise<PlanPrintContent> {
  const [plan, person] = await Promise.all([getPlan(planId, signal), getPerson(personId, signal)])
  const printsShots = sectionKeys.includes("shots")
  const printsTimeline = sectionKeys.includes("day")
  const printsKit = sectionKeys.includes("kit")

  const [shotList, planGear, timeline, shootDay, conditions, boardGroups, planParticipants, planNotes] = await Promise.all([
    printsShots || printsTimeline ? loadShotList(planId, signal) : null,
    printsShots || printsKit ? listPlanGear(planId, signal) : null,
    printsTimeline ? getTimeline(planId, signal) : null,
    printsTimeline ? loadShootDayWhenAvailable(planId, signal) : null,
    sectionKeys.includes("conditions") ? loadConditionsWhenAvailable(planId, signal) : null,
    sectionKeys.includes("moodboard") ? loadBoardGroups(planId, signal) : null,
    sectionKeys.includes("people") ? listPlanParticipants(planId, signal) : null,
    sectionKeys.includes("notes") ? loadNotesWithContent(planId, signal) : null,
  ])
  return { plan, person, shotList, planGear, timeline, shootDay, conditions, boardGroups, planParticipants, planNotes }
}

// Loads the plan, the person, and the data of every chosen tab for the print
// page, all at once. The page waits for this before it draws, because Chromium
// saves the PDF the moment the page says it is ready, and a tab still loading
// would be saved empty. A failure keeps the API's sentence, which the server
// returns to the export dialog.
export function usePlanPrintContent(
  planId: string,
  personId: string | null,
  sectionKeys: PrintableSectionKey[],
): PlanPrintContentLoad {
  const [planPrintContentLoad, setPlanPrintContentLoad] = useState<PlanPrintContentLoad>({ loadStatus: "loading" })
  const sectionKeysText = sectionKeys.join(",")

  useEffect(() => {
    if (personId === null) {
      return
    }
    const abortController = new AbortController()
    const requestedSectionKeys = sectionKeysText.split(",").filter(Boolean) as PrintableSectionKey[]
    loadPlanPrintContent(planId, personId, requestedSectionKeys, abortController.signal)
      .then((planPrintContent) => setPlanPrintContentLoad({ loadStatus: "loaded", planPrintContent }))
      .catch((error: unknown) => {
        if (isRequestCancelled(error)) {
          return
        }
        setPlanPrintContentLoad({
          loadStatus: "failed",
          errorMessage: errorText(error, "The plan could not be loaded for the PDF."),
        })
      })
    return () => {
      abortController.abort()
    }
  }, [planId, personId, sectionKeysText])

  if (personId === null) {
    return { loadStatus: "failed", errorMessage: "No person was chosen for the print page." }
  }
  return planPrintContentLoad
}
