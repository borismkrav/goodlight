// The shapes of the Pinterest routes. They mirror `pinterest_models.py`.

// One picture found by a Pinterest search. `thumbnail_url` is the small copy
// the grid loads; `image_url` is the full-size picture the server downloads and
// stores when the pin is saved to a mood board. `pin_url` is the pin's page on
// Pinterest and `alt_text` is Pinterest's description of the picture, which
// becomes the reference's caption. `width_px` and `height_px` are the size of
// the full-size picture: the grid reserves each tile's shape from them before
// the picture loads.
export type PinterestPin = {
  pin_id: string
  thumbnail_url: string
  image_url: string
  pin_url: string
  alt_text: string
  width_px: number
  height_px: number
}

// One batch of search results. `has_more` is false once Pinterest has nothing
// further for the search, so the panel stops asking for more.
export type PinterestPinPage = {
  pins: PinterestPin[]
  has_more: boolean
}

// How many pins the first search asks for, and how many each scroll to the bottom
// adds. The first batch is large so a wide panel is full at once and the person
// has something to scroll through; the next ones are smaller to answer quickly.
// Pinterest answers about 50 pins per request, so these are two and one requests.
export const PINTEREST_FIRST_BATCH_PIN_COUNT = 96
export const PINTEREST_NEXT_BATCH_PIN_COUNT = 48

// The longest search the server accepts (`MAXIMUM_QUERY_LENGTH` in `pinterest_router.py`).
// A pin's description is cut to this length when it is used as a search.
export const PINTEREST_QUERY_MAX_LENGTH = 100
