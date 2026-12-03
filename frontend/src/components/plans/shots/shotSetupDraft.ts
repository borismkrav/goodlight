import type { NewShotSetup, ShotLocation, ShotSetup } from "../../../api/shotTypes.ts"

// The value of the location list that means "No location".
export const NO_LOCATION_VALUE = ""

// What the person has typed and picked so far into the setup fields of a form,
// before it is sent. The name is kept as typed, spaces and all, so the input
// shows exactly what was typed; `buildNewShotSetupFromDraft` cleans it up when
// the form is sent. `shotLocationId` is the id of the picked location, or
// `NO_LOCATION_VALUE` for none.
export type ShotSetupDraft = {
  setupName: string
  shotLocationId: string
}

export const EMPTY_SHOT_SETUP_DRAFT: ShotSetupDraft = { setupName: "", shotLocationId: NO_LOCATION_VALUE }

// The setup fields of a setup being edited, as the form first shows them.
export function draftOfExistingSetup(shotSetup: ShotSetup): ShotSetupDraft {
  return { setupName: shotSetup.setup_name, shotLocationId: shotSetup.shot_location_id ?? NO_LOCATION_VALUE }
}

// A setup needs a name; the location is optional.
export function draftHasSetupName(shotSetupDraft: ShotSetupDraft): boolean {
  return shotSetupDraft.setupName.trim() !== ""
}

// The setup the API is sent. Spaces around the name are dropped. A location that
// is no longer on the plan (another tab or Claude deleted it while the form was
// open) is sent as null, so the setup is saved with no location and not refused.
export function buildNewShotSetupFromDraft(
  shotSetupDraft: ShotSetupDraft,
  locations: ShotLocation[],
): NewShotSetup {
  const pickedLocationIsOnPlan = locations.some((location) => location.shot_location_id === shotSetupDraft.shotLocationId)
  return {
    setup_name: shotSetupDraft.setupName.trim(),
    shot_location_id: pickedLocationIsOnPlan ? shotSetupDraft.shotLocationId : null,
  }
}
