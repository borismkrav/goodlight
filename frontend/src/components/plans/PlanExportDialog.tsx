import { useState } from "react"
import { errorText } from "../../api/apiClient.ts"
import { exportPlanPdf } from "../../api/planExportClient.ts"
import type { PlanListItem } from "../../api/types.ts"
import { useShowSnackbar } from "../../contexts/snackbarContext.ts"
import type { PlanActions } from "../../hooks/usePlanActions.ts"
import {
  colorsOfThemeChoice,
  printablePlanSections,
  type PlanExportThemeChoice,
} from "../../print/planPrintOptions.ts"
import { saveFileFromBlob } from "../../saveFileFromBlob.ts"
import { ConfirmDialog } from "../ConfirmDialog.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { SegmentedToggle, type SegmentedToggleChoice } from "../SegmentedToggle.tsx"
import { TimelineFormatToggle, type TimelineFormat } from "./day/TimelineFormatToggle.tsx"
import { MoodboardGroupingToggle, type MoodboardGrouping } from "./moodboard/MoodboardGroupingToggle.tsx"
import type { PrintableSectionKey } from "./planSections.ts"

const exportConfirmButtonClassName =
  "flex cursor-pointer items-center gap-2 rounded-shape-sm bg-primary-container px-4 h-control-md text-body-md font-medium text-on-primary-container transition-colors hover:bg-primary-fixed-dim"

const themeChoices: SegmentedToggleChoice<PlanExportThemeChoice>[] = [
  { value: "light", label: "Light", iconName: "light_mode" },
  { value: "dark", label: "Dark", iconName: "dark_mode" },
  { value: "app", label: "My theme", iconName: "palette" },
]

// The light or dark scheme on screen right now, which "My theme" prints.
// `useAppliedThemePreference` keeps it on the <html> element, already worked
// out from a "system" setting.
function appliedColorSchemeOfPage(): "light" | "dark" {
  return document.documentElement.dataset.theme === "light" ? "light" : "dark"
}

// The plan's name as a file name. The characters a file system refuses in a
// name become dashes, so "Rooftop / Golden hour" saves as "Rooftop - Golden hour.pdf".
function pdfFileNameOf(planName: string): string {
  const safePlanName = planName.replace(/[\\/:*?"<>|]+/g, "-").trim()
  return `${safePlanName === "" ? "plan" : safePlanName}.pdf`
}

type PlanExportFormProps = {
  plan: PlanListItem
  onClose: () => void
}

// The choices and the request of one export. Every tab starts ticked.
function PlanExportForm({ plan, onClose }: PlanExportFormProps) {
  const showSnackbar = useShowSnackbar()
  const [selectedSectionKeys, setSelectedSectionKeys] = useState<PrintableSectionKey[]>(() =>
    printablePlanSections.map((section) => section.key),
  )
  // One section per folder by default, so the printed board keeps the folder
  // headings the person set up. This choice is for the export only and never
  // changes the tab.
  const [moodboardGrouping, setMoodboardGrouping] = useState<MoodboardGrouping>("folders")
  // The chart by default, the same view the Timeline tab shows on screen. Like
  // the grouping, it is for the export only.
  const [timelineFormat, setTimelineFormat] = useState<TimelineFormat>("gantt")
  const [themeChoice, setThemeChoice] = useState<PlanExportThemeChoice>("light")
  const [isExporting, setIsExporting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  function toggleSection(sectionKey: PrintableSectionKey) {
    setSelectedSectionKeys((currentSectionKeys) =>
      currentSectionKeys.includes(sectionKey)
        ? currentSectionKeys.filter((currentSectionKey) => currentSectionKey !== sectionKey)
        : [...currentSectionKeys, sectionKey],
    )
  }

  async function exportSelectedSections() {
    if (isExporting || selectedSectionKeys.length === 0) {
      return
    }
    setIsExporting(true)
    setErrorMessage(null)
    const sectionKeysInTabOrder = printablePlanSections
      .map((section) => section.key)
      .filter((sectionKey) => selectedSectionKeys.includes(sectionKey))
    try {
      const pdfBlob = await exportPlanPdf(plan.plan_id, {
        sectionKeys: sectionKeysInTabOrder,
        ...colorsOfThemeChoice(themeChoice, appliedColorSchemeOfPage()),
        moodboardGrouping,
        timelineFormat,
      })
      saveFileFromBlob(pdfBlob, pdfFileNameOf(plan.plan_name))
      showSnackbar({ tone: "success", message: "The PDF is downloaded." })
      onClose()
    } catch (error: unknown) {
      setErrorMessage(errorText(error, "The PDF could not be made."))
    } finally {
      setIsExporting(false)
    }
  }

  return (
    <ConfirmDialog
      iconName="picture_as_pdf"
      iconWellClassName="bg-primary-container/15 text-primary"
      heading="Export as PDF"
      body={
        <div className="flex flex-col gap-5">
          <span className="block">
            Choose what to share. The overview is always the cover page.
          </span>
          <fieldset className="flex flex-col gap-1" disabled={isExporting}>
            <legend className="mb-2 eyebrow-label">Tabs</legend>
            {printablePlanSections.map((section) => {
              const isSelected = selectedSectionKeys.includes(section.key)
              const showsMoodboardGrouping = section.key === "moodboard" && isSelected
              const showsTimelineFormat = section.key === "day" && isSelected
              return (
                <div key={section.key} className="flex flex-col">
                  <label
                    className="flex h-control-md cursor-pointer items-center gap-3 rounded-shape-sm px-3 transition-colors hover:bg-surface-container-high"
                  >
                    <input
                      type="checkbox"
                      className="size-4 accent-primary-container"
                      checked={isSelected}
                      onChange={() => toggleSection(section.key)}
                    />
                    <MaterialIcon size="md" name={section.iconName} className="text-primary" />
                    <span className="text-body-md text-on-surface">{section.label}</span>
                  </label>
                  {showsMoodboardGrouping ? (
                    <div className="flex py-2 pl-3">
                      <MoodboardGroupingToggle
                        moodboardGrouping={moodboardGrouping}
                        isDisabled={isExporting}
                        areLabelsHiddenOnNarrowPage={false}
                        onMoodboardGroupingChange={setMoodboardGrouping}
                      />
                    </div>
                  ) : null}
                  {showsTimelineFormat ? (
                    <div className="flex py-2 pl-3">
                      <TimelineFormatToggle
                        timelineFormat={timelineFormat}
                        isDisabled={isExporting}
                        onTimelineFormatChange={setTimelineFormat}
                      />
                    </div>
                  ) : null}
                </div>
              )
            })}
          </fieldset>
          <div className="flex flex-col gap-2">
            <span className="eyebrow-label">Theme</span>
            <div className="flex">
              <SegmentedToggle
                ariaLabel="PDF theme"
                choices={themeChoices}
                selectedValue={themeChoice}
                onSelect={setThemeChoice}
                isDisabled={isExporting}
              />
            </div>
          </div>
        </div>
      }
      confirmLabel={isExporting ? "Exporting…" : "Export PDF"}
      confirmIconName={isExporting ? "hourglass_top" : "download"}
      confirmClassName={exportConfirmButtonClassName}
      isConfirmPending={isExporting}
      isConfirmDisabled={selectedSectionKeys.length === 0}
      shouldConfirmOnCommandEnter
      errorMessage={errorMessage}
      onCancel={onClose}
      onConfirm={() => {
        void exportSelectedSections()
      }}
    />
  )
}

// The "Export as PDF" dialog. It shows only while `planActions` holds a plan
// to export, so the plans page, the left nav, and the plan page can each render
// it next to `PlanDeleteDialog`. The form is keyed by plan, so opening the
// dialog for another plan starts with fresh choices.
export function PlanExportDialog({ planActions }: { planActions: PlanActions }) {
  const { planPendingExport } = planActions
  if (planPendingExport === null) {
    return null
  }
  return (
    <PlanExportForm
      key={planPendingExport.plan_id}
      plan={planPendingExport}
      onClose={planActions.closeExportDialog}
    />
  )
}
