// The shapes of the shot routes. They mirror `shot_models.py`.

// The framing of a shot. These are presets, not a standard, so a shot may have
// none (null).
export type ShotType = "establishing" | "wide" | "full_length" | "medium" | "close_up" | "detail"

// `suggested` is a shot Claude proposed that the person has not answered.
export type ShotStatus = "suggested" | "accepted" | "removed"

// How far a shot has got on the shoot day. It is separate from `ShotStatus`,
// which is only about whether the person reviewed a suggestion.
export type ShotCaptureStatus = "planned" | "captured" | "skipped"

// One shot on a plan's shot list. `shot_id` never changes: the number the tab
// shows ("01") is worked out from the order, never stored. `sequence` is the
// shot's place inside its setup. A shot has no scheduled time: where it sits on
// the shoot day is a block on the Shoot Day schedule (`timelineTypes.ts`), and
// that block is also the only place the shot's length is set.
// `pose` and `lighting` are optional notes. `captured_at` is when the shot was
// marked captured, kept apart from any planned time. `plan_gear_ids` are the
// kit items planned for the shot, in the order they were picked, and empty when
// none is planned. `reference_image_url` is where the picture is loaded from, or
// null when the shot has none.
export type Shot = {
  shot_id: string
  plan_id: string
  shot_setup_id: string | null
  sequence: number
  title: string
  description: string | null
  shot_type: ShotType | null
  pose: string | null
  lighting: string | null
  plan_gear_ids: string[]
  capture_status: ShotCaptureStatus
  captured_at: string | null
  shot_status: ShotStatus
  reference_image_updated_at: string | null
  created_at: string
  reference_image_url: string | null
}

// A place the photographer will shoot at, such as "Rooftop". It may hold no
// setup yet, so places can be listed before anything is planned at them. The
// number the tab shows ("Location 01") is worked out from the order, never
// stored.
export type ShotLocation = {
  shot_location_id: string
  plan_id: string
  sequence: number
  location_name: string
  created_at: string
}

// One arrangement of light, camera, and background that several shots share.
// The letter the tab shows ("A") is worked out from the order, never stored.
// `shot_location_id` is the location the setup is under, or null for no location.
export type ShotSetup = {
  shot_setup_id: string
  plan_id: string
  shot_location_id: string | null
  sequence: number
  setup_name: string
  created_at: string
}

// What the Shots tab loads. All three lists are in display order: the setups
// follow the locations (the setups with no location come last), the shots follow
// the setups, and the shots that are not in a setup come last.
export type ShotList = {
  locations: ShotLocation[]
  setups: ShotSetup[]
  shots: Shot[]
}

// What the Add shot form sends. `shot_setup_id` is null for a shot that is not
// in a setup.
export type NewShot = {
  title: string
  description: string | null
  shot_setup_id: string | null
  shot_type: ShotType | null
  pose: string | null
  lighting: string | null
  plan_gear_ids: string[]
}

// What an edit sends. A field that is left out keeps its stored value, and a
// field sent as null is cleared.
export type ShotUpdate = Partial<NewShot>

// What the shot form sends when "Add setup" is picked in its Setup list.
export type NewShotSetup = {
  setup_name: string
  shot_location_id: string | null
}

export type ShotSetupUpdate = Partial<NewShotSetup>

// What the Add location form sends. A location starts with no setup.
export type NewShotLocation = {
  location_name: string
}

export type ShotLocationUpdate = NewShotLocation

// One group of shots in a drag: the shots of one setup, or of no setup when
// `shot_setup_id` is null, from first to last.
export type ShotGroupArrangement = {
  shot_setup_id: string | null
  shot_ids: string[]
}

// One location in a drag: the setups under it, or the setups with no location
// when `shot_location_id` is null, from first to last.
export type LocationGroupArrangement = {
  shot_location_id: string | null
  setup_ids: string[]
}

// What a drag sends: the locations in order with the setups under each, and the
// shots in each setup. It must name every location, every setup, and every shot
// the list shows, or the API answers 409.
export type ShotArrangement = {
  location_groups: LocationGroupArrangement[]
  shot_groups: ShotGroupArrangement[]
}
