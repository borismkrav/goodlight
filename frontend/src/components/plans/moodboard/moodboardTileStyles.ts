// The shape of a tile that has no picture size to follow yet: a square with
// rounded corners. An upload in progress uses it, because its picture is not
// stored and has no size on the board yet. A saved picture is drawn at its own
// shape by the masonry layout.
export const MOODBOARD_TILE_SHAPE_CLASS_NAME = "relative aspect-square overflow-hidden rounded-shape-md"

// The border and fill of a tile that holds a picture or an upload.
export const MOODBOARD_FILLED_TILE_CLASS_NAME =
  "border border-surface-container-high/60 bg-surface-container-lowest shadow-raised"
