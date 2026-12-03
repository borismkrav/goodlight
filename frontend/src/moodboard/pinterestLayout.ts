// The size of the Pinterest panel's grid. A tile keeps about the same width
// whatever the panel's width: a wider panel gets more columns, not bigger
// pictures, so more of the search fits on the screen. The person picks how big
// that width is (`PinterestTileSize`).

// The sizes of tile the person can pick. "small" is the default and shows the most pictures.
export type PinterestTileSize = "small" | "medium" | "large"

export const DEFAULT_PINTEREST_TILE_SIZE: PinterestTileSize = "small"

// How one tile size lays out the grid.
type PinterestTileLayout = {
  // The width a tile aims for, in pixels. Columns share the panel's width equally,
  // so a tile ends up between this and about half as wide again (just below the width
  // where another column would fit).
  targetWidthPx: number
  // The fewest columns. "small" and "medium" keep two so the narrowest panel still
  // shows a grid and not one long strip. "large" may use one, because a single wide
  // column is what a large picture in a narrow panel looks like.
  minimumColumnCount: number
}

const TILE_LAYOUT_BY_SIZE: Record<PinterestTileSize, PinterestTileLayout> = {
  small: { targetWidthPx: 150, minimumColumnCount: 2 },
  medium: { targetWidthPx: 240, minimumColumnCount: 2 },
  large: { targetWidthPx: 360, minimumColumnCount: 1 },
}

// The gap between tiles, in pixels. `react-photo-album` takes the gap as a number
// and not as a class; 12 is the `gap-3` step of the spacing scale.
export const PINTEREST_TILE_SPACING_PX = 12

// How many columns fit a grid of this width at the tile size's target width.
export function pinterestColumnCountFor(gridWidthPx: number, tileSize: PinterestTileSize): number {
  const { targetWidthPx, minimumColumnCount } = TILE_LAYOUT_BY_SIZE[tileSize]
  const columnsThatFit = Math.floor((gridWidthPx + PINTEREST_TILE_SPACING_PX) / (targetWidthPx + PINTEREST_TILE_SPACING_PX))
  return Math.max(minimumColumnCount, columnsThatFit)
}

// Whether a stored text is one of the tile sizes, so a stored value that no longer
// exists falls back to the default instead of breaking the layout.
export function isPinterestTileSize(text: string | null): text is PinterestTileSize {
  return text === "small" || text === "medium" || text === "large"
}
