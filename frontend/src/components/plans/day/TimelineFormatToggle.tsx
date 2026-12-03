import { SegmentedToggle, type SegmentedToggleChoice } from "../../SegmentedToggle.tsx"

// How the Timeline tab is drawn in the PDF: "list" is the call sheet (every
// block in time order), "gantt" is the chart the tab shows on screen, and "both"
// is the chart followed by the call sheet. The backend names the same three
// values in `PlanExportTimelineFormat` (`plan_export_models.py`).
export type TimelineFormat = "list" | "gantt" | "both"

const timelineFormatChoices: SegmentedToggleChoice<TimelineFormat>[] = [
  { value: "list", label: "List", iconName: "view_list" },
  { value: "gantt", label: "Chart", iconName: "bar_chart" },
  { value: "both", label: "Both", iconName: "dashboard" },
]

type TimelineFormatToggleProps = {
  timelineFormat: TimelineFormat
  isDisabled: boolean
  onTimelineFormatChange: (timelineFormat: TimelineFormat) => void
}

// The switch in the export dialog, under the Timeline tab's checkbox, between
// the call sheet, the Gantt chart, and both. It is the same `SegmentedToggle` as
// `MoodboardGroupingToggle`.
export function TimelineFormatToggle({
  timelineFormat,
  isDisabled,
  onTimelineFormatChange,
}: TimelineFormatToggleProps) {
  return (
    <SegmentedToggle
      ariaLabel="Timeline format"
      choices={timelineFormatChoices}
      selectedValue={timelineFormat}
      isDisabled={isDisabled}
      onSelect={onTimelineFormatChange}
    />
  )
}
