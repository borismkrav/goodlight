import { useState, type FormEvent } from "react"
import type { NewShotLocation } from "../../../api/shotTypes.ts"
import { PRIMARY_BUTTON_CLASS_NAME, SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { TEXT_INPUT_CLASS_NAME, textInputBoxClassName } from "../../../pages/settings/settingsTextInputClassNames.ts"
import { Button } from "../../Button.tsx"
import { buildNameTakenMessage, isNameTaken } from "../../../duplicateName.ts"
import { useConfirmedSave } from "../../../hooks/useConfirmedSave.ts"

type ShotLocationFormProps = {
  // The names of the plan's locations, so the form can refuse a name already on the list.
  existingLocationNames: string[]
  // Sends the new location. Resolves true when it was saved, so the form can close.
  onSave: (newShotLocation: NewShotLocation) => Promise<boolean>
  onCancel: () => void
}

// The form behind the Shots tab's Add location button. A location is a place the
// photographer will shoot at, such as "Rooftop" or "Harbor steps". Only the name
// is asked for: the location starts with no setup, so the places can be listed
// first and the shots planned at each one afterwards. A name already on the list
// is refused: a sentence under the field says so and the Add button is greyed out.
export function ShotLocationForm({ existingLocationNames, onSave, onCancel }: ShotLocationFormProps) {
  const [locationName, setLocationName] = useState("")
  const { isSaving, save } = useConfirmedSave({ onSaved: onCancel })

  const isTypedNameTaken = isNameTaken(existingLocationNames, locationName)
  const canSubmit = locationName.trim() !== "" && !isTypedNameTaken

  async function submitLocation(submitEvent: FormEvent) {
    submitEvent.preventDefault()
    if (!canSubmit) {
      return
    }
    await save(() => onSave({ location_name: locationName.trim() }))
  }

  return (
    <form
      onSubmit={submitLocation}
      className="flex flex-col gap-4 rounded-shape-md border border-surface-container-high/60 bg-surface-container-low p-5 shadow-raised"
    >
      <label className="flex flex-col gap-2">
        <span className="eyebrow-label">Location name</span>
        <div className={textInputBoxClassName()}>
          <input
            type="text"
            value={locationName}
            maxLength={120}
            autoFocus
            placeholder="Rooftop"
            className={TEXT_INPUT_CLASS_NAME}
            onChange={(changeEvent) => setLocationName(changeEvent.target.value)}
          />
        </div>
        {isTypedNameTaken ? (
          <span role="alert" className="text-label-md text-error">
            {buildNameTakenMessage("location", locationName)}
          </span>
        ) : null}
      </label>
      <div className="flex items-center gap-3">
        <Button type="submit" disabled={!canSubmit || isSaving} className={PRIMARY_BUTTON_CLASS_NAME}>
          Add location
        </Button>
        <Button type="button" className={SECONDARY_BUTTON_CLASS_NAME} onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  )
}
