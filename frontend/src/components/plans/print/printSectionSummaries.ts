import type { PlanPrintContent } from "../../../hooks/usePlanPrintContent.ts"
import type { PrintableSectionKey } from "../planSections.ts"

// The one-line count each printed section shows under its title and on the
// cover's list of contents, such as "12 shots". Only what the person accepted
// is counted, because the PDF prints only that: a suggestion Claude made that
// nobody has answered is not part of the plan yet.

function countLabel(count: number, singularNoun: string, pluralNoun: string): string {
  return `${count} ${count === 1 ? singularNoun : pluralNoun}`
}

export function printSectionSummaryOf(sectionKey: PrintableSectionKey, planPrintContent: PlanPrintContent): string {
  switch (sectionKey) {
    case "shots": {
      const acceptedShots = (planPrintContent.shotList?.shots ?? []).filter((shot) => shot.shot_status === "accepted")
      return countLabel(acceptedShots.length, "shot", "shots")
    }
    case "day": {
      if (planPrintContent.timeline === null) {
        return "Not scheduled yet"
      }
      const acceptedEntries = planPrintContent.timeline.entries.filter(
        (entry) => entry.timeline_status === "accepted",
      )
      return countLabel(acceptedEntries.length, "block", "blocks")
    }
    case "conditions": {
      const conditions = planPrintContent.conditions
      if (conditions === null || conditions.sunChart === null) {
        return "Not available yet"
      }
      return conditions.weatherChart === null ? "Natural light only" : "Natural light and forecast"
    }
    case "kit": {
      const acceptedItems = (planPrintContent.planGear ?? []).filter((item) => item.plan_gear_status === "accepted")
      return countLabel(acceptedItems.length, "item", "items")
    }
    case "moodboard": {
      let referenceCount = 0
      for (const boardGroup of planPrintContent.boardGroups ?? []) {
        referenceCount += boardGroup.references.length
      }
      return countLabel(referenceCount, "reference", "references")
    }
    case "people":
      return countLabel(planPrintContent.planParticipants?.length ?? 0, "person", "people")
    case "notes":
      return countLabel(planPrintContent.planNotes?.length ?? 0, "note", "notes")
    default: {
      const unhandledSectionKey: never = sectionKey
      throw new Error(`Unknown plan section: ${String(unhandledSectionKey)}`)
    }
  }
}
