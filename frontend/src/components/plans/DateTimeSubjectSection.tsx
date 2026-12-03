import { useState } from "react"
import { editShootSchedule } from "../../api/planClient.ts"
import { shootDateLabelOf } from "../../api/shootScheduleLabel.ts"
import type { Plan } from "../../api/types.ts"
import { useSessionPanel } from "../../contexts/sessionPanelContext.ts"
import { useInlineNameEditor } from "../../hooks/useInlineNameEditor.ts"
import { useShootScheduleSaver } from "../../hooks/useShootScheduleSaver.ts"
import { ErrorMessage } from "../ErrorMessage.tsx"
import { DateTimeSection, SubjectSection } from "./ShootDetailSections.tsx"
import { canEditShootSchedule, timeWindowLabelOf } from "./shootDetailLines.ts"

type DateTimeSubjectSectionProps = {
  plan: Plan
  isSearchingForLocations: boolean
  // Layout classes from the grid the section sits in, such as its column span.
  className: string
}

// The Overview's Date, time & subject section: the shoot's date, its time window
// and its subject, each with a pencil, so a small change does not need a message
// to Claude.
//
// This component holds what the pencils share: which panel is open, the saving
// state, and the saves. Each save goes to the server, which keeps the old
// schedule as history, and the new plan is shown everywhere through the session
// panel. A schedule edit keeps the approved location. Only one of the date and
// time panels is open at a time. The section has no clipping edge, because the
// calendar hangs below the date row and may extend past the section.
export function DateTimeSubjectSection({ plan, isSearchingForLocations, className }: DateTimeSubjectSectionProps) {
  const { showUpdatedPlan } = useSessionPanel()
  const [openPanel, setOpenPanel] = useState<"date" | "time" | null>(null)
  const { isSaving, saveErrorMessage, saveShootScheduleEdit, clearSaveErrorMessage } = useShootScheduleSaver(
    plan.plan_id,
  )
  const subjectEditor = useInlineNameEditor<Plan>({
    nameForId: (planId) => (planId === plan.plan_id ? (plan.shoot_schedule?.subject ?? "") : null),
    saveName: (planId, subject) => editShootSchedule(planId, { subject }),
    onSaved: showUpdatedPlan,
    saveFailureMessage: "The subject could not be saved.",
  })

  const shootSchedule = plan.shoot_schedule
  if (shootSchedule === null) {
    return null
  }
  const isEditable = canEditShootSchedule(plan, isSearchingForLocations)
  const subjectText = shootSchedule.subject ?? ""
  const dateLabel = shootDateLabelOf(shootSchedule)
  const timeLabel = timeWindowLabelOf(plan)
  const storedShootDateIso = shootSchedule.shoot_date

  function openPanelFor(panel: "date" | "time") {
    clearSaveErrorMessage()
    setOpenPanel(panel)
  }

  function closePanel() {
    clearSaveErrorMessage()
    setOpenPanel(null)
  }

  async function saveShootDate(pickedDateIso: string) {
    if (pickedDateIso === storedShootDateIso) {
      closePanel()
      return
    }
    const wasSaved = await saveShootScheduleEdit({ shoot_date: pickedDateIso })
    if (wasSaved) {
      setOpenPanel(null)
    }
  }

  async function saveShootTime(windowStartLocal: string, windowEndLocal: string) {
    const wasSaved = await saveShootScheduleEdit({
      window_start_local: windowStartLocal,
      window_end_local: windowEndLocal,
    })
    if (wasSaved) {
      setOpenPanel(null)
    }
  }

  return (
    <section aria-label="Date, time and subject" className={`${className} flex flex-col gap-4`}>
      {dateLabel === null && timeLabel === null ? null : (
        <DateTimeSection
          dateLabel={dateLabel}
          timeLabel={timeLabel}
          shootSchedule={shootSchedule}
          isEditable={isEditable}
          openPanel={openPanel}
          isSaving={isSaving}
          saveErrorMessage={saveErrorMessage}
          onOpenPanel={openPanelFor}
          onClosePanel={closePanel}
          onSaveDate={(pickedDateIso) => void saveShootDate(pickedDateIso)}
          onSaveTime={(windowStartLocal, windowEndLocal) => void saveShootTime(windowStartLocal, windowEndLocal)}
        />
      )}
      {subjectText === "" ? null : (
        <SubjectSection
          subjectText={subjectText}
          isEditable={isEditable}
          isBeingEdited={subjectEditor.editingId === plan.plan_id}
          draftSubject={subjectEditor.draftName}
          onDraftSubjectChange={subjectEditor.setDraftName}
          onSave={() => void subjectEditor.save()}
          onCancel={subjectEditor.cancel}
          onStartEditing={() => subjectEditor.startEditing(plan.plan_id, subjectText)}
        />
      )}
      {subjectEditor.nameSaveError ? (
        <ErrorMessage message={subjectEditor.nameSaveError} onRetry={() => void subjectEditor.save()} />
      ) : null}
    </section>
  )
}
