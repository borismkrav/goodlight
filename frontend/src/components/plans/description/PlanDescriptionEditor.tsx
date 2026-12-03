import { useState } from "react"
import type { NoteEditorState } from "../../../api/planNoteTypes.ts"
import { MAX_PLAN_DESCRIPTION_LENGTH, type PlanDescriptionUpdate } from "../../../api/types.ts"
import { usePlanDescriptionSave } from "../../../hooks/usePlanDescriptionSave.ts"
import { Button } from "../../Button.tsx"
import { ChangedElsewhereNotice } from "../../ChangedElsewhereNotice.tsx"
import { ErrorMessage } from "../../ErrorMessage.tsx"
import { PlanRichTextEditor } from "../notes/PlanRichTextEditor.tsx"

// What the person typed. The revision is added when Save sends it, because it
// can change when the person keeps their version over a newer one.
type PlanDescriptionDraft = Omit<PlanDescriptionUpdate, "base_description_revision">

type PlanDescriptionEditorProps = {
  planId: string
  // The saved description the editor starts from, or null while the plan has none.
  descriptionJson: NoteEditorState | null
  // The plan's description revision when the editor opened. Save sends it, so a
  // save from a tab whose copy is out of date is refused instead of replacing a
  // newer description.
  descriptionRevision: number
  // Called when the person cancels, or after a save that worked.
  onClose: () => void
}

// The description in edit mode: the same toolbar and editor the Notes tab uses,
// with Cancel and Save under it. Nothing is stored while the person types.
// Save sends the whole text to the server and closes the editor only when the
// server accepted it, so a failed save keeps the words on the screen. Saving
// text with no words removes the description. Save does nothing until
// something was typed, because the text on the screen is already the stored one.
//
// Command+Enter (Ctrl+Enter) presses Save from anywhere in the editor. The
// editor is not a `<form>`, because its link field is a form and forms cannot
// nest, so `data-submit-scope` and `data-submit-button` tell
// `useSubmitFormOnCommandEnter` which button to press.
//
// When another tab or window saved the description after this editor opened,
// the save is refused and `ChangedElsewhereNotice` replaces the error: "Load the
// newer version" starts the editor again from the stored text, and "Keep my
// version" saves the person's words over it.
export function PlanDescriptionEditor({
  planId,
  descriptionJson,
  descriptionRevision,
  onClose,
}: PlanDescriptionEditorProps) {
  const { isSaving, saveErrorMessage, isChangedElsewhere, saveDescription, loadLatestPlan } =
    usePlanDescriptionSave(planId)
  const [draftDescription, setDraftDescription] = useState<PlanDescriptionDraft | null>(null)
  // The text the editor was built from and the revision it belongs to. Both
  // change only when the person loads the newer version.
  const [startingDescription, setStartingDescription] = useState({
    descriptionJson,
    baseDescriptionRevision: descriptionRevision,
    editorGeneration: 0,
  })

  async function saveDraftOnRevision(baseDescriptionRevision: number) {
    if (draftDescription === null) {
      onClose()
      return
    }
    const wasSaved = await saveDescription({ ...draftDescription, base_description_revision: baseDescriptionRevision })
    if (wasSaved) {
      onClose()
    }
  }

  async function loadNewerVersion() {
    const latestPlan = await loadLatestPlan()
    if (latestPlan === null) {
      return
    }
    setDraftDescription(null)
    setStartingDescription({
      descriptionJson: latestPlan.description_json,
      baseDescriptionRevision: latestPlan.description_revision,
      editorGeneration: startingDescription.editorGeneration + 1,
    })
  }

  async function keepMyVersion() {
    const latestPlan = await loadLatestPlan()
    if (latestPlan === null) {
      return
    }
    setStartingDescription({ ...startingDescription, baseDescriptionRevision: latestPlan.description_revision })
    await saveDraftOnRevision(latestPlan.description_revision)
  }

  function saveDraft() {
    void saveDraftOnRevision(startingDescription.baseDescriptionRevision)
  }

  return (
    <div data-submit-scope className="flex flex-col gap-3">
      <PlanRichTextEditor
        key={startingDescription.editorGeneration}
        namespace="PlanDescription"
        initialEditorState={startingDescription.descriptionJson}
        ariaLabel="Plan description"
        placeholder="Describe the plan. Use # for a heading, - for a list, or [] for a checklist."
        minHeightClassName="min-h-32"
        maxCharacters={MAX_PLAN_DESCRIPTION_LENGTH}
        cardClassName="shadow-raised"
        footer={
          <div className="flex items-center gap-3">
            <Button
              type="button"
              disabled={isSaving}
              className="flex h-control-md cursor-pointer items-center rounded-shape-sm px-4 text-label-lg text-on-surface-variant transition-colors hover:bg-surface-container-high hover:text-on-surface disabled:cursor-not-allowed disabled:opacity-50"
              onClick={onClose}
            >
              Cancel
            </Button>
            <Button
              type="button"
              data-submit-button
              disabled={isSaving}
              className="flex h-control-md cursor-pointer items-center rounded-shape-sm border border-primary/30 bg-primary-container/20 px-4 text-label-lg text-primary transition-colors hover:bg-primary-container/30 disabled:cursor-wait disabled:opacity-50"
              onClick={saveDraft}
            >
              {isSaving ? "Saving…" : "Save"}
            </Button>
          </div>
        }
        onContentChange={(contentJson, contentText) =>
          setDraftDescription({ description_json: contentJson, description_text: contentText })
        }
      />
      {saveErrorMessage !== null && isChangedElsewhere ? (
        <ChangedElsewhereNotice
          message={saveErrorMessage}
          onLoadNewerVersion={() => void loadNewerVersion()}
          onKeepMyVersion={() => void keepMyVersion()}
          isBusy={isSaving}
        />
      ) : null}
      {saveErrorMessage !== null && !isChangedElsewhere ? (
        <ErrorMessage message={saveErrorMessage} onRetry={saveDraft} />
      ) : null}
    </div>
  )
}
