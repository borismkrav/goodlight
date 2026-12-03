import type { TimelineFormat } from "../components/plans/day/TimelineFormatToggle.tsx"
import type { MoodboardGrouping } from "../components/plans/moodboard/MoodboardGroupingToggle.tsx"
import { isPlanTabSection, planSections, type PrintableSectionKey } from "../components/plans/planSections.ts"

// What goes into a plan's PDF: the tabs printed with the cover page, and the
// colors the pages use. The export dialog builds these choices, the API passes
// them on to Chromium in the print page's address, and the print page reads
// them back from that address. The parameter names (`sections`,
// `color_scheme`, `uses_custom_colors`, `moodboard_grouping`, `timeline_format`)
// are the ones `plan_export_models.py` and
// `build_plan_print_page_url` in `plan_pdf_export_service.py` use, so a rename
// must be made in all three places.

export type PlanPrintColorScheme = "light" | "dark"

export type PlanPrintOptions = {
  // In the order the tab bar shows them, whatever order the address listed them in.
  sectionKeys: PrintableSectionKey[]
  colorScheme: PlanPrintColorScheme
  // True to print with the person's own colors from the Appearance settings page.
  usesCustomColors: boolean
  // Whether the Moodboard tab prints one section per folder or one flat run of
  // pictures. It has no effect when the moodboard is not among `sectionKeys`.
  moodboardGrouping: MoodboardGrouping
  // Whether the Timeline tab prints as a call sheet, as the Gantt chart, or as
  // both. It has no effect when the timeline is not among `sectionKeys`.
  timelineFormat: TimelineFormat
}

// Every tab that can be printed, in tab bar order. Overview is the cover page,
// so it is always printed and never listed here. A new tab in `planSections`
// shows up in the export dialog without a change here.
export const printablePlanSections = planSections.filter(isPlanTabSection)

const printableSectionKeys: PrintableSectionKey[] = printablePlanSections.map((section) => section.key)

// A tab that prints as its own numbered section after the cover. The Notes tab
// is the one tab that does not: its notes print on the cover, under the shoot
// facts, so the reader sees them before anything else.
export type SectionKeyPrintedAfterCover = Exclude<PrintableSectionKey, "notes">

type SectionPrintedAfterCover = (typeof printablePlanSections)[number] & { key: SectionKeyPrintedAfterCover }

function isPrintedAfterCover(section: (typeof printablePlanSections)[number]): section is SectionPrintedAfterCover {
  return section.key !== "notes"
}

// The chosen tabs that print as numbered sections after the cover, in tab bar
// order. Their numbers count only these, so a PDF without a Notes section has
// no gap in its numbering.
export function sectionsPrintedAfterCoverOf(sectionKeys: PrintableSectionKey[]): SectionPrintedAfterCover[] {
  const chosenSections = printablePlanSections.filter((section) => sectionKeys.includes(section.key))
  return chosenSections.filter(isPrintedAfterCover)
}

function isPrintableSectionKey(candidateKey: string): candidateKey is PrintableSectionKey {
  return printableSectionKeys.some((sectionKey) => sectionKey === candidateKey)
}

// The call sheet is the format every export had before the chart existed, so
// it is what a missing or unknown value means.
function readTimelineFormat(timelineFormatText: string | null): TimelineFormat {
  return timelineFormatText === "gantt" || timelineFormatText === "both" ? timelineFormatText : "list"
}

// Reads the choices out of the print page's address. A tab name the page does
// not know is dropped rather than failing the whole export, and a repeated tab
// is printed once.
export function readPlanPrintOptions(searchParams: URLSearchParams): PlanPrintOptions {
  const requestedSectionKeys = searchParams.getAll("sections").filter(isPrintableSectionKey)
  const sectionKeys = printableSectionKeys.filter((sectionKey) => requestedSectionKeys.includes(sectionKey))
  const colorScheme: PlanPrintColorScheme = searchParams.get("color_scheme") === "dark" ? "dark" : "light"
  const usesCustomColors = searchParams.get("uses_custom_colors") === "true"
  const moodboardGrouping: MoodboardGrouping = searchParams.get("moodboard_grouping") === "folders" ? "folders" : "flat"
  const timelineFormat = readTimelineFormat(searchParams.get("timeline_format"))
  return { sectionKeys, colorScheme, usesCustomColors, moodboardGrouping, timelineFormat }
}

// Writes the choices as query parameters, one `sections` entry per tab, for
// the export request.
export function buildPlanPrintSearchParams(planPrintOptions: PlanPrintOptions): URLSearchParams {
  const searchParams = new URLSearchParams()
  for (const sectionKey of planPrintOptions.sectionKeys) {
    searchParams.append("sections", sectionKey)
  }
  searchParams.append("color_scheme", planPrintOptions.colorScheme)
  searchParams.append("uses_custom_colors", planPrintOptions.usesCustomColors ? "true" : "false")
  searchParams.append("moodboard_grouping", planPrintOptions.moodboardGrouping)
  searchParams.append("timeline_format", planPrintOptions.timelineFormat)
  return searchParams
}

// The three looks the export dialog offers. "My theme" is the look the person
// sees in the app right now: their light or dark choice and their own colors.
export type PlanExportThemeChoice = "light" | "dark" | "app"

// The colors of a theme choice. `appliedColorScheme` is the scheme the app is
// showing at this moment, which is what "My theme" prints: a person whose
// setting is "system" gets the scheme their computer is in, because Chromium
// on the server cannot know it.
export function colorsOfThemeChoice(
  themeChoice: PlanExportThemeChoice,
  appliedColorScheme: PlanPrintColorScheme,
): Pick<PlanPrintOptions, "colorScheme" | "usesCustomColors"> {
  switch (themeChoice) {
    case "light":
      return { colorScheme: "light", usesCustomColors: false }
    case "dark":
      return { colorScheme: "dark", usesCustomColors: false }
    case "app":
      return { colorScheme: appliedColorScheme, usesCustomColors: true }
    default: {
      const unhandledThemeChoice: never = themeChoice
      throw new Error(`Unknown theme choice: ${String(unhandledThemeChoice)}`)
    }
  }
}
