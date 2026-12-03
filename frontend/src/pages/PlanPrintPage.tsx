import { useEffect, useMemo, useRef, useState, type RefObject } from "react"
import { useParams, useSearchParams } from "react-router-dom"
import { ConditionsPrintSection } from "../components/plans/print/ConditionsPrintSection.tsx"
import { KitPrintSection } from "../components/plans/print/KitPrintSection.tsx"
import type { TimelineFormat } from "../components/plans/day/TimelineFormatToggle.tsx"
import type { MoodboardGrouping } from "../components/plans/moodboard/MoodboardGroupingToggle.tsx"
import { MoodboardPrintSection } from "../components/plans/print/MoodboardPrintSection.tsx"
import { PeoplePrintSection } from "../components/plans/print/PeoplePrintSection.tsx"
import { PlanPrintCover } from "../components/plans/print/PlanPrintCover.tsx"
import { PrintSection } from "../components/plans/print/PrintSectionParts.tsx"
import { printSectionSummaryOf } from "../components/plans/print/printSectionSummaries.ts"
import { ShotListPrintSection } from "../components/plans/print/ShotListPrintSection.tsx"
import { TimelinePrintSection } from "../components/plans/print/TimelinePrintSection.tsx"
import { useAppliedFontPreference } from "../hooks/useAppliedFontPreference.ts"
import { useAppliedThemeColors } from "../hooks/useAppliedThemeColors.ts"
import { useAppliedThemePreference } from "../hooks/useAppliedThemePreference.ts"
import {
  usePlanPrintContent,
  type PlanPrintContent,
  type PlanPrintContentLoad,
} from "../hooks/usePlanPrintContent.ts"
import {
  readPlanPrintOptions,
  sectionsPrintedAfterCoverOf,
  type SectionKeyPrintedAfterCover,
} from "../print/planPrintOptions.ts"
import { readSelectedPersonId } from "../selectedPerson.ts"
import { NO_CUSTOM_THEME_COLORS, readThemeColorsOfPerson } from "../theme/themeColors.ts"

// What the page tells Chromium through `data-print-state` on its root element.
// `plan_pdf_export_service.py` waits for `ready` or `failed` before it saves
// the PDF, so the two names must match that file.
type PrintPageState = "loading" | "ready" | "failed"

// The CSS variable the page footer in `index.css` prints at the bottom left of
// every page after the cover.
const PRINT_FOOTER_LABEL_VARIABLE = "--print-footer-label"

// A plan name as a CSS string, so `content: var(--print-footer-label)` prints
// it. A quote or a backslash in the name would otherwise end the string early.
function cssStringOf(text: string): string {
  const escapedText = text.replaceAll("\\", "\\\\").replaceAll('"', '\\"').replaceAll("\n", " ")
  return `"${escapedText}"`
}

// Resolves once every picture inside the page has loaded or failed. A picture
// that fails still counts as done, so one broken link cannot hold up the PDF.
async function waitForPicturesToFinish(pageRoot: HTMLElement): Promise<void> {
  const pictures = Array.from(pageRoot.querySelectorAll("img"))
  const unfinishedPictures = pictures.filter((picture) => !picture.complete)
  await Promise.all(
    unfinishedPictures.map(
      (picture) =>
        new Promise<void>((resolvePicture) => {
          picture.addEventListener("load", () => resolvePicture(), { once: true })
          picture.addEventListener("error", () => resolvePicture(), { once: true })
        }),
    ),
  )
}

function waitForNextFrame(): Promise<void> {
  return new Promise((resolveFrame) => requestAnimationFrame(() => resolveFrame()))
}

// Says `ready` only after the content is drawn, every picture has arrived, and
// every web font (the person's font and the icon font) is loaded. Chromium
// saves the PDF the moment this happens, so saying it earlier would print
// empty boxes and icon names in place of icons. Two frames are awaited at the
// end so Lexical has written the notes into the page.
function usePrintPageState(
  planPrintContentLoad: PlanPrintContentLoad,
  pageRootRef: RefObject<HTMLDivElement | null>,
): PrintPageState {
  const [picturesAndFontsAreReady, setPicturesAndFontsAreReady] = useState(false)
  const contentIsLoaded = planPrintContentLoad.loadStatus === "loaded"

  useEffect(() => {
    const pageRoot = pageRootRef.current
    if (!contentIsLoaded || pageRoot === null) {
      return
    }
    let pageIsStillOpen = true
    async function waitForPicturesAndFonts(loadedPageRoot: HTMLElement) {
      await waitForNextFrame()
      await waitForPicturesToFinish(loadedPageRoot)
      await document.fonts.ready
      await waitForNextFrame()
      await waitForNextFrame()
      if (pageIsStillOpen) {
        setPicturesAndFontsAreReady(true)
      }
    }
    void waitForPicturesAndFonts(pageRoot)
    return () => {
      pageIsStillOpen = false
    }
  }, [contentIsLoaded, pageRootRef])

  if (planPrintContentLoad.loadStatus === "failed") {
    return "failed"
  }
  return picturesAndFontsAreReady ? "ready" : "loading"
}

function PrintedSectionContent({
  sectionKey,
  planPrintContent,
  moodboardGrouping,
  timelineFormat,
}: {
  sectionKey: SectionKeyPrintedAfterCover
  planPrintContent: PlanPrintContent
  moodboardGrouping: MoodboardGrouping
  timelineFormat: TimelineFormat
}) {
  switch (sectionKey) {
    case "shots":
      return (
        <ShotListPrintSection
          shotList={planPrintContent.shotList ?? { locations: [], setups: [], shots: [] }}
          planGear={planPrintContent.planGear ?? []}
        />
      )
    case "day":
      return (
        <TimelinePrintSection
          timeline={planPrintContent.timeline}
          shootDay={planPrintContent.shootDay}
          shotList={planPrintContent.shotList}
          timelineFormat={timelineFormat}
        />
      )
    case "conditions":
      return (
        <ConditionsPrintSection
          person={planPrintContent.person}
          conditions={planPrintContent.conditions}
        />
      )
    case "kit":
      return <KitPrintSection planGear={planPrintContent.planGear ?? []} />
    case "moodboard":
      return (
        <MoodboardPrintSection
          boardGroups={planPrintContent.boardGroups ?? []}
          moodboardGrouping={moodboardGrouping}
        />
      )
    case "people":
      return <PeoplePrintSection planParticipants={planPrintContent.planParticipants ?? []} />
    default: {
      const unhandledSectionKey: never = sectionKey
      throw new Error(`Unknown plan section: ${String(unhandledSectionKey)}`)
    }
  }
}

// The page the server prints to make a plan's PDF, at
// `/print/plans/:planId?sections=...&color_scheme=...&uses_custom_colors=...&moodboard_grouping=...&timeline_format=...`.
// It sits outside the app shell, so there is no sidebar, session, or page fade,
// and outside `RequirePerson`, which would put the person's own theme on the
// page over the one chosen for the export. It loads the person itself, for
// their font and, when asked, their colors. Opened in an ordinary browser tab,
// it shows the same document, which is how a layout change is checked without
// exporting.
export function PlanPrintPage() {
  const { planId } = useParams()
  const [searchParams] = useSearchParams()
  const planPrintOptions = useMemo(() => readPlanPrintOptions(searchParams), [searchParams])
  const planPrintContentLoad = usePlanPrintContent(planId ?? "", readSelectedPersonId(), planPrintOptions.sectionKeys)
  const pageRootRef = useRef<HTMLDivElement>(null)
  const printPageState = usePrintPageState(planPrintContentLoad, pageRootRef)

  const loadedContent = planPrintContentLoad.loadStatus === "loaded" ? planPrintContentLoad.planPrintContent : null
  const person = loadedContent?.person ?? null
  const personThemeColors = person === null ? null : readThemeColorsOfPerson(person)
  useAppliedThemePreference(planPrintOptions.colorScheme)
  useAppliedFontPreference(person?.font_preference ?? null)
  useAppliedThemeColors(planPrintOptions.usesCustomColors ? personThemeColors : NO_CUSTOM_THEME_COLORS)

  const planName = loadedContent?.plan.plan_name ?? null
  useEffect(() => {
    if (planName === null) {
      return
    }
    document.title = planName
    document.documentElement.style.setProperty(PRINT_FOOTER_LABEL_VARIABLE, cssStringOf(planName))
  }, [planName])

  const errorMessage = planPrintContentLoad.loadStatus === "failed" ? planPrintContentLoad.errorMessage : undefined
  const printedSections = sectionsPrintedAfterCoverOf(planPrintOptions.sectionKeys)

  return (
    <div
      ref={pageRootRef}
      data-print-state={printPageState}
      data-print-error={errorMessage}
      className="min-h-screen bg-surface-container-lowest font-sans text-on-surface"
    >
      <div className="mx-auto flex max-w-page-narrow flex-col px-8 py-10 print:max-w-none print:p-0">
        {errorMessage !== undefined ? <p className="text-body-lg text-error">{errorMessage}</p> : null}
        {loadedContent === null ? null : (
          <>
            <PlanPrintCover planPrintContent={loadedContent} />
            {printedSections.map((section, sectionIndex) => (
              <PrintSection
                key={section.key}
                sectionNumber={sectionIndex + 1}
                label={section.label}
                iconName={section.iconName}
                summary={printSectionSummaryOf(section.key, loadedContent)}
              >
                <PrintedSectionContent
                  sectionKey={section.key}
                  planPrintContent={loadedContent}
                  moodboardGrouping={planPrintOptions.moodboardGrouping}
                  timelineFormat={planPrintOptions.timelineFormat}
                />
              </PrintSection>
            ))}
          </>
        )}
      </div>
    </div>
  )
}
