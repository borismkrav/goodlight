import type { PinterestTileSize } from "../../moodboard/pinterestLayout.ts"
import { SegmentedToggle, type SegmentedToggleChoice } from "../SegmentedToggle.tsx"

const pinterestTileSizeChoices: SegmentedToggleChoice<PinterestTileSize>[] = [
  { value: "small", label: "Small", iconName: "apps" },
  { value: "medium", label: "Medium", iconName: "grid_view" },
  { value: "large", label: "Large", iconName: "crop_square" },
]

type PinterestTileSizeToggleProps = {
  pinterestTileSize: PinterestTileSize
  onPinterestTileSizeChange: (pinterestTileSize: PinterestTileSize) => void
}

// The switch above the Pinterest grid that picks how big the pictures are: small,
// medium or large. It is the same `SegmentedToggle` as the Moodboard tab's
// List / Cards switch, so the two look and slide alike.
export function PinterestTileSizeToggle({ pinterestTileSize, onPinterestTileSizeChange }: PinterestTileSizeToggleProps) {
  return (
    <SegmentedToggle
      ariaLabel="Picture size"
      choices={pinterestTileSizeChoices}
      selectedValue={pinterestTileSize}
      onSelect={onPinterestTileSizeChange}
    />
  )
}
