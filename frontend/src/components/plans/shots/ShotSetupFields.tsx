import { useId } from "react"
import type { ShotLocation } from "../../../api/shotTypes.ts"
import { TEXT_INPUT_CLASS_NAME, textInputBoxClassName } from "../../../pages/settings/settingsTextInputClassNames.ts"
import { formatShotNumber } from "../../../shots/shotListLayout.ts"
import { DropdownSelect, type DropdownSelectChoice } from "../../DropdownSelect.tsx"
import { NO_LOCATION_VALUE, type ShotSetupDraft } from "./shotSetupDraft.ts"

type ShotSetupFieldsProps = {
  shotSetupDraft: ShotSetupDraft
  onChange: (shotSetupDraft: ShotSetupDraft) => void
  // The plan's locations, in list order, which a setup can be put under.
  locations: ShotLocation[]
}

// The name and location inputs of a setup, shared by the setup form (Edit, and
// a location's Add a setup) and by the Add shot form when "Add setup" is picked
// in its Setup list. A setup is
// one arrangement of light, camera, and background that several shots share,
// such as "Natural light" or "Backlit sunset", and it may be under one of the
// plan's locations, such as "Rooftop". Locations are added with the Add
// location button, so this list only picks one that exists.
export function ShotSetupFields({ shotSetupDraft, onChange, locations }: ShotSetupFieldsProps) {
  const locationLabelId = useId()
  const locationChoices: DropdownSelectChoice<string>[] = [
    { value: NO_LOCATION_VALUE, label: "No location" },
    ...locations.map((location, locationPosition) => ({
      value: location.shot_location_id,
      label: `Location ${formatShotNumber(locationPosition + 1)} — ${location.location_name}`,
    })),
  ]
  const pickedLocationIsAvailable = locationChoices.some((choice) => choice.value === shotSetupDraft.shotLocationId)
  return (
    <div className="grid grid-cols-1 gap-4 page-medium:grid-cols-2">
      <label className="flex flex-col gap-2">
        <span className="eyebrow-label">Setup name</span>
        <div className={textInputBoxClassName()}>
          <input
            type="text"
            value={shotSetupDraft.setupName}
            maxLength={80}
            autoFocus
            placeholder="Natural light"
            className={TEXT_INPUT_CLASS_NAME}
            onChange={(changeEvent) => onChange({ ...shotSetupDraft, setupName: changeEvent.target.value })}
          />
        </div>
      </label>
      <div className="flex flex-col gap-2">
        <span id={locationLabelId} className="eyebrow-label">
          Location (optional)
        </span>
        <DropdownSelect
          labelId={locationLabelId}
          choices={locationChoices}
          selectedValue={pickedLocationIsAvailable ? shotSetupDraft.shotLocationId : NO_LOCATION_VALUE}
          onSelect={(shotLocationId) => onChange({ ...shotSetupDraft, shotLocationId })}
          widthClassName="w-full"
        />
        {locations.length === 0 ? (
          <span className="text-body-sm text-on-surface-variant">
            No locations yet. Use Add location above the list to add one.
          </span>
        ) : null}
      </div>
    </div>
  )
}
