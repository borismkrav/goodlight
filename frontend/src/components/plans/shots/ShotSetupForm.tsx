import { useState, type FormEvent } from "react"
import type { NewShotSetup, ShotLocation } from "../../../api/shotTypes.ts"
import { PRIMARY_BUTTON_CLASS_NAME, SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { Button } from "../../Button.tsx"
import { ShotSetupFields } from "./ShotSetupFields.tsx"
import { buildNewShotSetupFromDraft, draftHasSetupName, type ShotSetupDraft } from "./shotSetupDraft.ts"
import { useConfirmedSave } from "../../../hooks/useConfirmedSave.ts"

type ShotSetupFormProps = {
  // What the fields show when the form opens: the stored name and location of a
  // setup being edited, or an empty name under the location whose plus was pressed.
  initialDraft: ShotSetupDraft
  // The plan's locations, in list order, which the setup can be put under.
  locations: ShotLocation[]
  // Sends the setup. Resolves true when it was saved, so the form can close.
  onSave: (newShotSetup: NewShotSetup) => Promise<boolean>
  onCancel: () => void
}

// The form behind a setup's Edit button and a location's "Add a setup" button.
// Only the name is required, and the location list puts the setup under a
// location or takes it out of its location. A setup can also be made from the
// Setup list of the Add shot form, for the shot that goes in it.
export function ShotSetupForm({ initialDraft, locations, onSave, onCancel }: ShotSetupFormProps) {
  const [shotSetupDraft, setShotSetupDraft] = useState(initialDraft)
  const { isSaving, save } = useConfirmedSave({ onSaved: onCancel })

  const canSubmit = draftHasSetupName(shotSetupDraft)

  async function submitSetup(submitEvent: FormEvent) {
    submitEvent.preventDefault()
    if (!canSubmit) {
      return
    }
    await save(() => onSave(buildNewShotSetupFromDraft(shotSetupDraft, locations)))
  }

  return (
    <form
      onSubmit={submitSetup}
      className="flex flex-col gap-4 rounded-shape-md border border-surface-container-high/60 bg-surface-container-low p-5 shadow-raised"
    >
      <ShotSetupFields
        shotSetupDraft={shotSetupDraft}
        onChange={setShotSetupDraft}
        locations={locations}
      />
      <div className="flex items-center gap-3">
        <Button type="submit" disabled={!canSubmit || isSaving} className={PRIMARY_BUTTON_CLASS_NAME}>
          Save setup
        </Button>
        <Button type="button" className={SECONDARY_BUTTON_CLASS_NAME} onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  )
}
