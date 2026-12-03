import { updatePersonUnits } from "../../api/personClient.ts"
import type { DistanceUnit, TemperatureUnit } from "../../api/types.ts"
import { ErrorMessage } from "../../components/ErrorMessage.tsx"
import { SegmentedToggle, type SegmentedToggleChoice } from "../../components/SegmentedToggle.tsx"
import { useSelectedPerson } from "../../contexts/selectedPersonContext.ts"
import { useImmediatePersonSettingSave } from "../../hooks/useImmediatePersonSettingSave.ts"

// The values match the check `ck_person_units` on `planner.person`.
const temperatureUnitChoices: SegmentedToggleChoice<TemperatureUnit>[] = [
  { value: "celsius", label: "°C" },
  { value: "fahrenheit", label: "°F" },
]

const distanceUnitChoices: SegmentedToggleChoice<DistanceUnit>[] = [
  { value: "kilometers", label: "km" },
  { value: "miles", label: "mi" },
]

// The Units rows on the Appearance settings page: a Temperature toggle
// (°C / °F) and a Distance toggle (km / mi, which also switches wind speed
// between km/h and mph). They are two toggles and not one Metric / Imperial
// switch because people mix them, such as Celsius with miles.
//
// A click saves at once with `PUT /api/people/{person_id}/units` through
// `useImmediatePersonSettingSave`, like the Theme and Font rows. One route
// stores both units, so each toggle sends the unit it changed together with the
// other toggle's stored unit. Both toggles are disabled while either request
// runs: otherwise a second click on the other toggle would send the first
// toggle's old value and undo it.
export function UnitsField() {
  const person = useSelectedPerson()
  const temperatureUnitSave = useImmediatePersonSettingSave<TemperatureUnit>({
    savedValue: person.temperature_unit,
    saveSetting: (temperatureUnit) =>
      updatePersonUnits(person.person_id, {
        temperature_unit: temperatureUnit,
        distance_unit: person.distance_unit,
      }),
    successMessage: "Temperature unit saved",
    failureMessage: "Your temperature unit could not be saved.",
  })
  const distanceUnitSave = useImmediatePersonSettingSave<DistanceUnit>({
    savedValue: person.distance_unit,
    saveSetting: (distanceUnit) =>
      updatePersonUnits(person.person_id, {
        temperature_unit: person.temperature_unit,
        distance_unit: distanceUnit,
      }),
    successMessage: "Distance unit saved",
    failureMessage: "Your distance unit could not be saved.",
  })
  const isEitherSaving = temperatureUnitSave.isSaving || distanceUnitSave.isSaving

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col items-start gap-2">
        <span className="text-body-lg text-on-surface">Temperature</span>
        <SegmentedToggle
          ariaLabel="Temperature unit"
          choices={temperatureUnitChoices}
          selectedValue={temperatureUnitSave.shownValue}
          onSelect={temperatureUnitSave.saveValue}
          isDisabled={isEitherSaving}
        />
      </div>
      {temperatureUnitSave.errorMessage === null ? null : (
        <ErrorMessage message={temperatureUnitSave.errorMessage} />
      )}
      <div className="flex flex-col items-start gap-2">
        <span className="text-body-lg text-on-surface">Distance and speed</span>
        <SegmentedToggle
          ariaLabel="Distance unit"
          choices={distanceUnitChoices}
          selectedValue={distanceUnitSave.shownValue}
          onSelect={distanceUnitSave.saveValue}
          isDisabled={isEitherSaving}
        />
      </div>
      {distanceUnitSave.errorMessage === null ? null : (
        <ErrorMessage message={distanceUnitSave.errorMessage} />
      )}
    </div>
  )
}
