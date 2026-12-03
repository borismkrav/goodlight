// The width of the sticky column with the location names, in rem so it grows with the
// reader's font size. The person drags the column's right edge to change it, and
// the width stays between the minimum and the maximum so the column can neither
// vanish nor cover the time area. The chart lays out its rows with the width, and
// the Shoot Day tab uses it to scroll the shoot window into view, so both read one
// number.
export const DEFAULT_LOCATION_LABEL_WIDTH_REMS = 10
export const MINIMUM_LOCATION_LABEL_WIDTH_REMS = 7
export const MAXIMUM_LOCATION_LABEL_WIDTH_REMS = 24

// How big the chart draws a block and the picture of a shot at the start of it.
// The three sizes step up by one even amount, 1.5 rem (24px, six steps of the 4px
// spacing scale), so the picture grows by the same amount each time. A block is
// the picture plus 1 rem of room around it, and a row of blocks adds 0.5 rem
// between one row and the next, so a chart row is always tall enough for its pictures.
// Every height is in rem, so it grows with the reader's font size.
export type BlockSize = {
  blockSizeKey: "small" | "medium" | "large"
  label: string
  thumbnailRems: number
  blockHeightRems: number
  rowHeightRems: number
}

const BLOCK_SIZE_STEP_REMS = 1.5
const BLOCK_ROOM_AROUND_THUMBNAIL_REMS = 1
const BLOCK_ROW_GAP_REMS = 0.5

function buildBlockSize(blockSizeKey: BlockSize["blockSizeKey"], label: string, stepCount: number): BlockSize {
  const thumbnailRems = BLOCK_SIZE_STEP_REMS * (stepCount + 1)
  const blockHeightRems = thumbnailRems + BLOCK_ROOM_AROUND_THUMBNAIL_REMS
  return {
    blockSizeKey,
    label,
    thumbnailRems,
    blockHeightRems,
    rowHeightRems: blockHeightRems + BLOCK_ROW_GAP_REMS,
  }
}

export const BLOCK_SIZES: BlockSize[] = [
  buildBlockSize("small", "Small", 0),
  buildBlockSize("medium", "Medium", 1),
  buildBlockSize("large", "Large", 2),
]

// The size the chart opens at: medium, a picture of 3 rem.
export const DEFAULT_BLOCK_SIZE: BlockSize = BLOCK_SIZES[1]

export function clampLocationLabelWidthRems(widthRems: number): number {
  return Math.min(MAXIMUM_LOCATION_LABEL_WIDTH_REMS, Math.max(MINIMUM_LOCATION_LABEL_WIDTH_REMS, widthRems))
}
