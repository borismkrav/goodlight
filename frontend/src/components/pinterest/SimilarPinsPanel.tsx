import { motion, useIsPresent } from "motion/react"
import { useEffect } from "react"
import { searchPinterestPins } from "../../api/pinterestClient.ts"
import type { PinterestPin } from "../../api/pinterestTypes.ts"
import { useDurationSecondsUnlessReducedMotion } from "../../hooks/useDurationSecondsUnlessReducedMotion.ts"
import { usePinBatches } from "../../hooks/usePinBatches.ts"
import type { PinterestTileSize } from "../../moodboard/pinterestLayout.ts"
import { buildSimilarSearchQuery, MAXIMUM_SIMILAR_PANEL_COUNT } from "../../moodboard/pinterestSimilarStack.ts"
import { MOTION_DURATION_MEDIUM_SECONDS, MOTION_EASE_EMPHASIZED } from "../../motionTokens.ts"
import { Button } from "../Button.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { TruncatedText } from "../TruncatedText.tsx"
import { PinterestPinGrid, type PinGridMessages } from "./PinterestPinGrid.tsx"

type SimilarPinsPanelProps = {
  planId: string
  // The pin the person chose "Find similar" on. The panel lists the pictures Pinterest's
  // search finds for the words of this pin's description.
  sourcePin: PinterestPin
  // How big the pictures are drawn, shared with the search and the other panels.
  pinterestTileSize: PinterestTileSize
  onPinterestTileSizeChange: (pinterestTileSize: PinterestTileSize) => void
  // Where this panel is in the stack: 1 is directly above the search.
  panelNumber: number
  // True for the panel on top. The panels beneath stay mounted, with their pictures and
  // scroll place, but cannot be reached until the person goes back to them.
  isTopPanel: boolean
  onBack: () => void
  onFindSimilar: (pin: PinterestPin) => void
  canFindSimilar: boolean
}

const SIMILAR_PINS_MESSAGES: PinGridMessages = {
  beforeFirstRequest: "",
  loadingFirstBatch: "Finding similar pictures…",
  noPictures: "Pinterest has no similar pictures for this one.",
  endOfList: "That is everything Pinterest has for this picture.",
  gridLabel: "Pictures similar to the chosen picture",
}

// A panel that covers the Pinterest tab and lists pictures similar to one pin: the ones
// Pinterest's search finds for the words of the pin's description (`buildSimilarSearchQuery`),
// because Pinterest does not give a logged-out reader the pins it shows as similar. It
// opens from "Find similar" in a pin's menu and can sit on top of another such panel,
// up to `MAXIMUM_SIMILAR_PANEL_COUNT` deep. The arrow in its top left corner closes it
// and shows the panel directly beneath. The pictures behave as in the search: they can
// be dragged onto the Moodboard tab or saved from the menu, and the menu can open the
// next panel.
//
// The pictures load when the panel appears. The panel slides in from the right, and
// out again when the person goes back.
export function SimilarPinsPanel({
  planId,
  sourcePin,
  pinterestTileSize,
  onPinterestTileSizeChange,
  panelNumber,
  isTopPanel,
  onBack,
  onFindSimilar,
  canFindSimilar,
}: SimilarPinsPanelProps) {
  const pinBatches = usePinBatches()
  const { loadFirstBatch } = pinBatches
  const isPresent = useIsPresent()
  const slideDurationSeconds = useDurationSecondsUnlessReducedMotion(MOTION_DURATION_MEDIUM_SECONDS)

  const similarSearchQuery = buildSimilarSearchQuery(sourcePin)

  function loadSimilarPins() {
    void loadFirstBatch(
      (offset, pinCount, signal) => searchPinterestPins(similarSearchQuery, offset, pinCount, signal),
      "Similar pictures could not be loaded.",
    )
  }

  // Loads the first batch once, when the panel appears. `loadSimilarPins` is made again
  // on every render, so listing it here would load the pictures again after each one.
  useEffect(() => {
    loadSimilarPins()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sourcePin.pin_id])

  return (
    <motion.div
      role="region"
      aria-label={`Pictures similar to ${similarSearchQuery}, panel ${panelNumber}`}
      className="absolute inset-0 flex flex-col bg-surface"
      initial={{ opacity: 0, x: 32 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: 32 }}
      transition={{ duration: slideDurationSeconds, ease: MOTION_EASE_EMPHASIZED }}
      // A panel beneath the top one is not reachable by pointer or keyboard, and the
      // panel that is leaving ignores the pointer while it slides away.
      inert={!isTopPanel || !isPresent}
    >
      <header className="flex shrink-0 items-center gap-3 border-b border-surface-container-high/60 p-4">
        <Button
          type="button"
          aria-label="Back"
          className="flex size-control-md shrink-0 cursor-pointer items-center justify-center rounded-full text-on-surface hover:bg-surface-container focus-visible:bg-surface-container"
          onClick={onBack}
        >
          <MaterialIcon size="md" name="arrow_back" />
        </Button>
        <img
          src={sourcePin.thumbnail_url}
          alt=""
          referrerPolicy="no-referrer"
          className="size-control-md shrink-0 rounded-shape-sm object-cover"
        />
        <div className="min-w-0 flex-1">
          <h2 className="text-title-sm text-on-surface">
            <TruncatedText text={`Like “${similarSearchQuery}”`} className="min-w-0" />
          </h2>
          <p className="text-body-sm text-outline">
            Panel {panelNumber} of {MAXIMUM_SIMILAR_PANEL_COUNT}
          </p>
        </div>
      </header>
      <PinterestPinGrid
        planId={planId}
        pinBatches={pinBatches}
        messages={SIMILAR_PINS_MESSAGES}
        pinterestTileSize={pinterestTileSize}
        onPinterestTileSizeChange={onPinterestTileSizeChange}
        hasRequestedList
        isShown={isTopPanel}
        onRetryFirstBatch={loadSimilarPins}
        onFindSimilar={onFindSimilar}
        canFindSimilar={canFindSimilar}
      />
    </motion.div>
  )
}
