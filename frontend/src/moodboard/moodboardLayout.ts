// The sizes of the mood board's masonry layout. A masonry layout puts every
// picture at its own shape in a set of columns of equal width, so the
// columns end at different heights and no row has to line up.

// The gap between pictures, in pixels. `react-photo-album` takes the gap as a
// number of pixels and not as a class; 12 is the `gap-3` step of the spacing scale.
export const MASONRY_SPACING_PX = 12

// How many columns fit a board of this width: three on a phone, up to six on a
// wide page, so a picture never gets narrower than about 150px. The width is
// the board's own, which already leaves out the sidebar and the session drawer.
export function masonryColumnCountFor(boardWidthPx: number): number {
  if (boardWidthPx < 520) {
    return 3
  }
  if (boardWidthPx < 780) {
    return 4
  }
  if (boardWidthPx < 1100) {
    return 5
  }
  return 6
}
