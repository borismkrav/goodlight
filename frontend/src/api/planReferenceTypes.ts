// The shapes of the plan reference (mood board) routes. They mirror `plan_reference_models.py`.

// One reference on a plan's mood board, always a stored copy of a picture: one the
// person uploaded, or one saved from a Pinterest pin.
// `image_url` is the image route the tile's `<img>` loads. `image_width_px` and
// `image_height_px` are the size of the stored picture: the masonry layout
// reserves each tile's shape from them before the picture has loaded, so the
// board does not jump while pictures arrive. `plan_reference_folder_id` is null
// for a picture that is not filed in a folder. `original_file_name` is the name
// of the file the person picked (no folder path), or an empty string when the
// app did not keep it; the board compares it with newly picked files to find a
// second copy of the same picture. `image_stored_at` is when the current
// picture was stored: it moves forward when the picture is replaced, and it is
// the version in `image_url`. `source_url` is the page the picture was saved from
// (a Pinterest pin), or an empty string for a file the person uploaded.
export type PlanReference = {
  plan_reference_id: string
  plan_id: string
  plan_reference_folder_id: string | null
  caption: string
  tags: string[]
  original_file_name: string
  source_url: string
  image_width_px: number
  image_height_px: number
  sort_position: number
  image_stored_at: string
  created_at: string
  updated_at: string
  image_url: string
}

// One folder of a plan's mood board.
export type PlanReferenceFolder = {
  plan_reference_folder_id: string
  plan_id: string
  folder_name: string
  sort_position: number
  created_at: string
  updated_at: string
}

// The pictures of one folder, or of the unsorted pictures when
// `plan_reference_folder_id` is null, in the order they should have.
export type ReferenceGroupArrangement = {
  plan_reference_folder_id: string | null
  plan_reference_ids: string[]
}

// The body of the request a drag sends: the whole board as it should look.
export type ReferenceArrangement = {
  folder_ids: string[]
  reference_groups: ReferenceGroupArrangement[]
}

// The longest caption the API stores.
export const MAX_REFERENCE_CAPTION_LENGTH = 300

// The longest folder name the API stores.
export const MAX_FOLDER_NAME_LENGTH = 60

// The longest tag the API stores, and the most tags one picture may have.
export const MAX_TAG_LENGTH = 24
export const MAX_TAGS_PER_REFERENCE = 8
