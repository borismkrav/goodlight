import { useId, useState, type FormEvent } from "react"
import type { PlanGear } from "../../../api/planGearTypes.ts"
import type { NewShot, NewShotSetup, Shot, ShotLocation, ShotSetup, ShotType } from "../../../api/shotTypes.ts"
import { PRIMARY_BUTTON_CLASS_NAME, SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { TEXT_INPUT_CLASS_NAME, textInputBoxClassName } from "../../../pages/settings/settingsTextInputClassNames.ts"
import { Button } from "../../Button.tsx"
import { DropdownSelect, type DropdownSelectChoice } from "../../DropdownSelect.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { MultiSelectDropdown } from "../../MultiSelectDropdown.tsx"
import { formatShotNumber, letterForSetupPosition } from "../../../shots/shotListLayout.ts"
import { ShotSetupFields } from "./ShotSetupFields.tsx"
import {
  buildNewShotSetupFromDraft,
  draftHasSetupName,
  EMPTY_SHOT_SETUP_DRAFT,
  NO_LOCATION_VALUE,
  type ShotSetupDraft,
} from "./shotSetupDraft.ts"
import { shotTypeLabels, shotTypesFromWidestToTightest } from "./shotLabels.ts"
import { useConfirmedSave } from "../../../hooks/useConfirmedSave.ts"

type ShotFormProps = {
  // The shot being edited, or null when the form adds a new one.
  editedShot: Shot | null
  // The setup the Setup list starts on when the form adds a new shot, such as
  // the setup whose plus button opened it. Left out, the list starts on "No
  // setup". It is ignored when `editedShot` is given, which keeps its own setup.
  initialShotSetupId?: string | null
  // The plan's setups, in list order, which a shot can be put in.
  setups: ShotSetup[]
  // The plan's locations, in list order, which a new setup can be put under.
  locations: ShotLocation[]
  // The plan's kit items a shot can name, any number of them: the accepted ones
  // and the suggested ones still waiting on the Kit tab. A removed item is never
  // in this list, and the server refuses it.
  kitItems: PlanGear[]
  // Adds the setup picked as "Add setup". Resolves to the new setup, or null
  // when it could not be added.
  onCreateSetup: (newShotSetup: NewShotSetup) => Promise<ShotSetup | null>
  // Sends the shot. Resolves true when it was saved, so the form can close.
  onSave: (newShot: NewShot) => Promise<boolean>
  onCancel: () => void
}

const NO_CHOICE_VALUE = ""
// The last row of the Setup list. Picking it shows the new setup's fields
// instead of naming an existing setup.
const NEW_SETUP_VALUE = "new-setup"

// What a text area is sent as: null when it holds only spaces, and the trimmed
// text otherwise, so "no note" has one spelling.
function nullIfBlank(typedText: string): string | null {
  const trimmedText = typedText.trim()
  return trimmedText === "" ? null : trimmedText
}

// What a dropdown's value is sent as: null when the person picked "No ..." or
// when the picked setup is no longer on the plan (another tab or Claude removed
// it while the form was open), and the value itself otherwise.
function nullUnlessChosen<Value extends string>(
  choiceValue: Value | typeof NO_CHOICE_VALUE,
  choiceIsAvailable: boolean,
): Value | null {
  if (choiceValue === NO_CHOICE_VALUE || !choiceIsAvailable) {
    return null
  }
  return choiceValue
}

const shotTypeChoices: DropdownSelectChoice<ShotType | typeof NO_CHOICE_VALUE>[] = [
  { value: NO_CHOICE_VALUE, label: "No type" },
  ...shotTypesFromWidestToTightest.map((shotType) => ({ value: shotType, label: shotTypeLabels[shotType] })),
]

// The form behind the Shots tab's Add shot button, the plus on a setup's heading
// (which starts the Setup list on that setup), and a shot's Edit button. A
// shot has a title, optional notes, the setup it is shot in, its framing (shot
// type), optional pose and lighting notes, and optionally the kit items planned
// for it, such as the wide lens and a reflector, picked from a list where any
// number can be ticked. The form has no clock time and no length: when a shot
// happens and how long it takes are both set on the Shoot Day chart. Only the
// title is required, so a shot can be written down in seconds and given structure later.
//
// The Setup list holds the plan's setups and, at the bottom, "Add setup". This
// is the only place a person adds a setup, so a setup is made for the shot that
// goes in it. Picking "Add setup" shows the setup's name and location fields;
// sending the form adds the setup first and then saves the shot in it. The
// new setup's location is picked from the plan's locations, which the Add
// location button adds.
export function ShotForm({
  editedShot,
  initialShotSetupId = null,
  setups,
  locations,
  kitItems,
  onCreateSetup,
  onSave,
  onCancel,
}: ShotFormProps) {
  const formId = useId()
  const [title, setTitle] = useState(editedShot?.title ?? "")
  const [description, setDescription] = useState(editedShot?.description ?? "")
  const initialSetupId = editedShot === null ? initialShotSetupId : editedShot.shot_setup_id
  const [shotSetupIdValue, setShotSetupIdValue] = useState<string>(initialSetupId ?? NO_CHOICE_VALUE)
  // The location the Setup list is narrowed to. It starts on the location of the
  // shot's setup. A shot sits under a location only through its setup, so this
  // list is how a person who made a location first reaches that location from
  // the Add shot button.
  const initialSetup = setups.find((setup) => setup.shot_setup_id === initialSetupId)
  const [shotLocationIdValue, setShotLocationIdValue] = useState<string>(
    initialSetup?.shot_location_id ?? NO_LOCATION_VALUE,
  )
  const [shotTypeValue, setShotTypeValue] = useState<ShotType | typeof NO_CHOICE_VALUE>(
    editedShot?.shot_type ?? NO_CHOICE_VALUE,
  )
  const [pose, setPose] = useState(editedShot?.pose ?? "")
  const [lighting, setLighting] = useState(editedShot?.lighting ?? "")
  const [planGearIdValues, setPlanGearIdValues] = useState<string[]>(editedShot?.plan_gear_ids ?? [])
  const [newShotSetupDraft, setNewShotSetupDraft] = useState<ShotSetupDraft>(EMPTY_SHOT_SETUP_DRAFT)
  const { isSaving, save } = useConfirmedSave({ onSaved: onCancel })

  const locationChoices: DropdownSelectChoice<string>[] = [
    { value: NO_LOCATION_VALUE, label: "No location" },
    ...locations.map((location, locationPosition) => ({
      value: location.shot_location_id,
      label: `Location ${formatShotNumber(locationPosition + 1)} — ${location.location_name}`,
    })),
  ]
  const pickedLocationIsAvailable = locations.some((location) => location.shot_location_id === shotLocationIdValue)
  const narrowedLocationId = pickedLocationIsAvailable ? shotLocationIdValue : NO_LOCATION_VALUE
  const isNarrowedToLocation = narrowedLocationId !== NO_LOCATION_VALUE
  // The letter of a setup is its place in the whole list, so narrowing the list
  // to one location keeps the letters the Shots tab shows.
  const setupsInScope = isNarrowedToLocation
    ? setups.filter((setup) => setup.shot_location_id === narrowedLocationId)
    : setups
  const setupChoicesInScope: DropdownSelectChoice<string>[] = setupsInScope.map((setup) => ({
    value: setup.shot_setup_id,
    label: `Setup ${letterForSetupPosition(setups.indexOf(setup))} — ${setup.setup_name}`,
  }))
  const setupChoices: DropdownSelectChoice<string>[] = [
    // A shot with no setup is under no location, so the choice is left out
    // while the list is narrowed to a location.
    ...(isNarrowedToLocation ? [] : [{ value: NO_CHOICE_VALUE, label: "No setup" }]),
    ...setupChoicesInScope,
    {
      value: NEW_SETUP_VALUE,
      label: "Add setup",
      leadingIcon: <MaterialIcon size="sm" name="add" className="text-primary" />,
    },
  ]
  const setupChoiceIsAvailable = setupChoices.some((choice) => choice.value === shotSetupIdValue)
  const isAddingNewSetup = shotSetupIdValue === NEW_SETUP_VALUE
  // A suggested item is marked, so the person knows it leaves the shot again if
  // they dismiss it on the Kit tab.
  const kitChoices: DropdownSelectChoice<string>[] = kitItems.map((kitItem) => ({
    value: kitItem.plan_gear_id,
    label: kitItem.plan_gear_status === "suggested" ? `${kitItem.display_name} (suggested)` : kitItem.display_name,
  }))
  const canSubmit = title.trim() !== "" && (!isAddingNewSetup || draftHasSetupName(newShotSetupDraft))

  // Narrows the Setup list to the picked location and moves the Setup choice
  // onto it: the location's first setup, or "Add setup" with the location
  // already filled in when the location has none. With "No location" picked the
  // choice is kept, and the full list comes back.
  function selectLocation(pickedLocationId: string) {
    setShotLocationIdValue(pickedLocationId)
    if (pickedLocationId === NO_LOCATION_VALUE) {
      return
    }
    const firstSetupOfLocation = setups.find((setup) => setup.shot_location_id === pickedLocationId)
    if (firstSetupOfLocation === undefined) {
      setShotSetupIdValue(NEW_SETUP_VALUE)
      setNewShotSetupDraft({ ...newShotSetupDraft, shotLocationId: pickedLocationId })
      return
    }
    setShotSetupIdValue(firstSetupOfLocation.shot_setup_id)
  }

  // Picking "Add setup" while the list is narrowed to a location starts the new
  // setup under that location, so the shot ends up where the person looked.
  function selectSetup(pickedSetupValue: string) {
    setShotSetupIdValue(pickedSetupValue)
    if (pickedSetupValue === NEW_SETUP_VALUE && isNarrowedToLocation) {
      setNewShotSetupDraft({ ...newShotSetupDraft, shotLocationId: narrowedLocationId })
    }
  }

  // Adds the typed setup and returns its id, or null when it could not be
  // added. The form then points at the new setup, so if the shot itself fails
  // to save, sending again reuses this setup instead of adding a second one.
  async function addNewSetupAndPickIt(): Promise<string | null> {
    const createdShotSetup = await onCreateSetup(buildNewShotSetupFromDraft(newShotSetupDraft, locations))
    if (createdShotSetup === null) {
      return null
    }
    setShotSetupIdValue(createdShotSetup.shot_setup_id)
    setNewShotSetupDraft(EMPTY_SHOT_SETUP_DRAFT)
    return createdShotSetup.shot_setup_id
  }

  async function submitShot(submitEvent: FormEvent) {
    submitEvent.preventDefault()
    if (!canSubmit) {
      return
    }
    await save(async () => {
      let shotSetupIdToSave = nullUnlessChosen(shotSetupIdValue, setupChoiceIsAvailable)
      if (isAddingNewSetup) {
        shotSetupIdToSave = await addNewSetupAndPickIt()
        if (shotSetupIdToSave === null) {
          return false
        }
      }
      return onSave({
        title: title.trim(),
        description: nullIfBlank(description),
        shot_setup_id: shotSetupIdToSave,
        shot_type: nullUnlessChosen(shotTypeValue, true),
        pose: nullIfBlank(pose),
        lighting: nullIfBlank(lighting),
        plan_gear_ids: planGearIdValues.filter((planGearId) =>
          kitChoices.some((choice) => choice.value === planGearId),
        ),
      })
    })
  }

  const setupLabelId = `${formId}-setup`
  const locationLabelId = `${formId}-location`
  const shotTypeLabelId = `${formId}-shot-type`
  const kitLabelId = `${formId}-kit`

  return (
    <form
      onSubmit={submitShot}
      className="flex flex-col gap-4 rounded-shape-md border border-surface-container-high/60 bg-surface-container-low p-5 shadow-raised"
    >
      <label className="flex flex-col gap-2">
        <span className="eyebrow-label">Shot</span>
        <div className={textInputBoxClassName()}>
          <input
            type="text"
            // The form replaces the shot's card (Edit shot) or opens at the top of the
            // list (Add shot), so a keyboard user's focus has nowhere else to be:
            // it starts on the title.
            autoFocus
            value={title}
            maxLength={120}
            placeholder="Skyline from the pier"
            className={TEXT_INPUT_CLASS_NAME}
            onChange={(changeEvent) => setTitle(changeEvent.target.value)}
          />
        </div>
      </label>
      <label className="flex flex-col gap-2">
        <span className="eyebrow-label">Notes (optional)</span>
        <div className={textInputBoxClassName({ heightClassName: "min-h-20" })}>
          <textarea
            value={description}
            maxLength={500}
            rows={2}
            placeholder="Wide, low angle, the bridge lights leading into the frame"
            className={`${TEXT_INPUT_CLASS_NAME} resize-none py-3`}
            onChange={(changeEvent) => setDescription(changeEvent.target.value)}
          />
        </div>
      </label>
      <div className="grid grid-cols-1 gap-4 page-medium:grid-cols-2">
        <label className="flex flex-col gap-2">
          <span className="eyebrow-label">Pose (optional)</span>
          <div className={textInputBoxClassName({ heightClassName: "min-h-20" })}>
            <textarea
              value={pose}
              maxLength={300}
              rows={2}
              placeholder="Looking over the left shoulder, hands in pockets"
              className={`${TEXT_INPUT_CLASS_NAME} resize-none py-3`}
              onChange={(changeEvent) => setPose(changeEvent.target.value)}
            />
          </div>
        </label>
        <label className="flex flex-col gap-2">
          <span className="eyebrow-label">Lighting (optional)</span>
          <div className={textInputBoxClassName({ heightClassName: "min-h-20" })}>
            <textarea
              value={lighting}
              maxLength={300}
              rows={2}
              placeholder="Backlit by the sunset, reflector fill from the front"
              className={`${TEXT_INPUT_CLASS_NAME} resize-none py-3`}
              onChange={(changeEvent) => setLighting(changeEvent.target.value)}
            />
          </div>
        </label>
        {locations.length > 0 ? (
          <div className="flex flex-col gap-2">
            <span id={locationLabelId} className="eyebrow-label">
              Location
            </span>
            <DropdownSelect
              labelId={locationLabelId}
              choices={locationChoices}
              selectedValue={narrowedLocationId}
              onSelect={selectLocation}
              widthClassName="w-full"
            />
          </div>
        ) : null}
        <div className="flex flex-col gap-2">
          <span id={setupLabelId} className="eyebrow-label">
            Setup
          </span>
          <DropdownSelect
            labelId={setupLabelId}
            choices={setupChoices}
            selectedValue={setupChoiceIsAvailable ? shotSetupIdValue : NO_CHOICE_VALUE}
            onSelect={selectSetup}
            widthClassName="w-full"
          />
        </div>
        <div className="flex flex-col gap-2">
          <span id={shotTypeLabelId} className="eyebrow-label">
            Shot type
          </span>
          <DropdownSelect
            labelId={shotTypeLabelId}
            choices={shotTypeChoices}
            selectedValue={shotTypeValue}
            onSelect={setShotTypeValue}
            widthClassName="w-full"
          />
        </div>
        <div className="flex flex-col gap-2">
          <span id={kitLabelId} className="eyebrow-label">
            Kit items
          </span>
          <MultiSelectDropdown
            labelId={kitLabelId}
            choices={kitChoices}
            selectedValues={planGearIdValues}
            onChange={setPlanGearIdValues}
            emptySelectionLabel={kitChoices.length === 0 ? "No kit items on this plan" : "No kit items"}
            isDisabled={kitChoices.length === 0}
            widthClassName="w-full"
          />
        </div>
      </div>
      {isAddingNewSetup ? (
        <div className="flex flex-col gap-3 rounded-shape-sm bg-surface-container p-4 ring-1 ring-primary-container/25">
          <span className="flex items-center gap-2 text-label-md font-medium uppercase tracking-wider text-primary">
            <MaterialIcon size="sm" name="layers" />
            New setup
          </span>
          <ShotSetupFields
            shotSetupDraft={newShotSetupDraft}
            onChange={setNewShotSetupDraft}
            locations={locations}
          />
        </div>
      ) : null}
      <div className="flex items-center gap-3">
        <Button type="submit" disabled={!canSubmit || isSaving} className={PRIMARY_BUTTON_CLASS_NAME}>
          {editedShot === null ? "Add shot" : "Save shot"}
        </Button>
        <Button type="button" className={SECONDARY_BUTTON_CLASS_NAME} onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  )
}
