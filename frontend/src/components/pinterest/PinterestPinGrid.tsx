import { AnimatePresence } from "motion/react"
import { useEffect, useRef, useState } from "react"
import { MasonryPhotoAlbum, type Photo } from "react-photo-album"
import "react-photo-album/masonry.css"
import type { PinterestPin } from "../../api/pinterestTypes.ts"
import type { PinBatches } from "../../hooks/usePinBatches.ts"
import { useDownloadPinterestPin } from "../../hooks/useDownloadPinterestPin.ts"
import { useSavePinterestPin } from "../../hooks/useSavePinterestPin.ts"
import {
  pinterestColumnCountFor,
  PINTEREST_TILE_SPACING_PX,
  type PinterestTileSize,
} from "../../moodboard/pinterestLayout.ts"
import { usePendingPinSaves } from "../../moodboard/pinterestPinSaves.ts"
import { buildSimilarSearchQuery, MAXIMUM_SIMILAR_PANEL_COUNT } from "../../moodboard/pinterestSimilarStack.ts"
import { ErrorMessage } from "../ErrorMessage.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { ScrollArea } from "../ScrollArea.tsx"
import type { ContextMenuPosition } from "../contextMenuPosition.ts"
import { PinterestPinMenu, type PinSaveDestination } from "./PinterestPinMenu.tsx"
import { PinterestPinPreview } from "./PinterestPinPreview.tsx"
import { PinterestPinTile } from "./PinterestPinTile.tsx"
import { PinterestSearchIllustration } from "./PinterestSearchIllustration.tsx"
import { PinterestTileSizeToggle } from "./PinterestTileSizeToggle.tsx"

// The sentences a grid shows around its pictures, so the search and a
// similar-pictures panel can each say what their own list is.
export type PinGridMessages = {
  // Shown before the list has been requested (the search before the first Enter).
  beforeFirstRequest: string
  // Shown while the first batch is loading.
  loadingFirstBatch: string
  // Shown when the first batch is empty.
  noPictures: string
  // Shown under the last picture, when Pinterest has no more.
  endOfList: string
  // The label of the grid for a screen reader.
  gridLabel: string
}

type PinterestPinGridProps = {
  // The plan on screen. Pins are saved to this plan's mood board.
  planId: string
  pinBatches: PinBatches
  messages: PinGridMessages
  // How big the pictures are drawn, and the callback the size switch above the grid calls.
  pinterestTileSize: PinterestTileSize
  onPinterestTileSizeChange: (pinterestTileSize: PinterestTileSize) => void
  // False until the list has been requested, so the grid shows `beforeFirstRequest`.
  hasRequestedList: boolean
  // True while the grid is the one the person is looking at. A grid covered by a
  // panel on top of it stops loading more, so a hidden list does not keep asking.
  isShown: boolean
  // Tries the first batch again, from the retry button of its error.
  onRetryFirstBatch: () => void
  // Opens the similar-pictures panel for a pin, from the pin's menu.
  onFindSimilar: (pin: PinterestPin) => void
  // False when the most panels are already open, so the menu item is disabled.
  canFindSimilar: boolean
}

// How early the next batch is requested, as a distance below the bottom of the
// scrolling area. The batch then arrives before the person reaches the end.
const LOAD_MORE_DISTANCE = "600px"

// How long to wait after a render before watching the bottom marker, so the masonry
// layout has measured the grid and placed the tiles.
const LAYOUT_SETTLE_DELAY_MS = 150

// The photo the masonry layout is given for one pin: the size the layout needs,
// and the pin itself for the tile.
type PinPhoto = Photo & {
  pin: PinterestPin
}

function buildPinPhoto(pin: PinterestPin): PinPhoto {
  return { key: pin.pin_id, src: pin.thumbnail_url, width: pin.width_px, height: pin.height_px, pin }
}

type OpenPinMenu = {
  pin: PinterestPin
  position: ContextMenuPosition
}

// The scrolling grid of Pinterest pictures that the search and each similar-pictures
// panel show. The grid starts with a large batch and loads the next one when the person
// scrolls near the bottom, so it keeps going like Pinterest's own site. Tiles stay the
// same size: a wider drawer shows more columns (`pinterestColumnCountFor`), not bigger
// pictures. A switch above the grid picks the size (small, medium or large); the choice
// is the caller's, so the search and every similar-pictures panel share it. A picture is added to the plan's mood board in one of two ways: dragged onto
// the Moodboard tab, or saved from its right-click menu into a chosen folder. The same
// menu's "Save image" puts the picture on the person's computer instead. Either way
// the server downloads the picture and stores a copy, so the board keeps it even if the
// pin is removed from Pinterest. The same menu opens a panel of similar pictures.
// When a new list starts loading, the grid scrolls back to the top.
//
// Where the pictures come from (a search, or the pins similar to one pin) is the
// caller's: it passes the list's `pinBatches` and the sentences for its own list.
export function PinterestPinGrid({
  planId,
  pinBatches,
  messages,
  pinterestTileSize,
  onPinterestTileSizeChange,
  hasRequestedList,
  isShown,
  onRetryFirstBatch,
  onFindSimilar,
  canFindSimilar,
}: PinterestPinGridProps) {
  const {
    pins,
    hasMorePins,
    isLoadingFirstBatch,
    isLoadingMore,
    firstBatchErrorMessage,
    loadMoreErrorMessage,
    loadMorePins,
  } = pinBatches
  const saveToMoodboard = useSavePinterestPin()
  const saveImageToComputer = useDownloadPinterestPin()
  const pendingPinSaves = usePendingPinSaves()
  const [openPinMenu, setOpenPinMenu] = useState<OpenPinMenu | null>(null)
  const [previewedPin, setPreviewedPin] = useState<PinterestPin | null>(null)
  const savingPinIds = new Set(
    pendingPinSaves.filter((pendingSave) => pendingSave.planId === planId).map((pendingSave) => pendingSave.pin.pin_id),
  )

  const scrollAreaRef = useRef<HTMLDivElement>(null)
  const bottomMarkerRef = useRef<HTMLDivElement>(null)
  const isBottomMarkerShown = pins.length > 0 && hasMorePins
  const canLoadMoreAutomatically = isShown && isBottomMarkerShown && loadMoreErrorMessage === null

  // Scrolls back to the top when a new list starts loading (a new search, or a retry
  // of the first batch). The old pictures stay on screen, dimmed, until the new ones
  // arrive, so without this the person would stay scrolled down in a list that is
  // about to be replaced and would not see the new first pictures.
  useEffect(() => {
    if (isLoadingFirstBatch) {
      scrollAreaRef.current?.scrollTo({ top: 0 })
    }
  }, [isLoadingFirstBatch])

  // Asks for the next batch when the marker under the last tile comes within
  // `LOAD_MORE_DISTANCE` of the scrolling area. The observer is made again after
  // every batch, and a new observer reports at once, so a batch that does not fill
  // the area (a tall window, a very wide drawer) loads the following one as well.
  // The observer starts a moment after the render: until the masonry library has
  // measured the grid it draws the tiles in a short stack, and the marker would sit
  // under that stack and look like the bottom. After a failed load it stays off, so a
  // broken connection is not retried in a loop; the Retry button asks again.
  useEffect(() => {
    const scrollArea = scrollAreaRef.current
    const bottomMarker = bottomMarkerRef.current
    if (!canLoadMoreAutomatically || scrollArea === null || bottomMarker === null || isLoadingFirstBatch || isLoadingMore) {
      return
    }
    const bottomObserver = new IntersectionObserver(
      (observedEntries) => {
        if (observedEntries.some((observedEntry) => observedEntry.isIntersecting)) {
          void loadMorePins()
        }
      },
      { root: scrollArea, rootMargin: `0px 0px ${LOAD_MORE_DISTANCE} 0px` },
    )
    const startObservingTimer = window.setTimeout(() => bottomObserver.observe(bottomMarker), LAYOUT_SETTLE_DELAY_MS)
    return () => {
      window.clearTimeout(startObservingTimer)
      bottomObserver.disconnect()
    }
  })

  // Why "Find similar" is disabled for this pin, or null when it is offered.
  function findSimilarUnavailableReasonFor(pin: PinterestPin): string | null {
    if (!canFindSimilar) {
      return `${MAXIMUM_SIMILAR_PANEL_COUNT} panels open`
    }
    return buildSimilarSearchQuery(pin) === "" ? "No description" : null
  }

  // Closes the large preview, if one is open, so the new similar panel is not hidden behind it.
  function findSimilarToPin(pin: PinterestPin) {
    setPreviewedPin(null)
    onFindSimilar(pin)
  }

  function savePinToDestination(pin: PinterestPin, destination: PinSaveDestination) {
    void saveToMoodboard({
      planId,
      pin,
      planReferenceFolderId: destination.planReferenceFolderId,
      destinationName: destination.destinationName,
    })
  }

  const isShowingFirstResults = isLoadingFirstBatch && pins.length === 0
  const hasNoResults = hasRequestedList && !isLoadingFirstBatch && firstBatchErrorMessage === null && pins.length === 0
  const gridDimClassName = isLoadingFirstBatch ? "opacity-60" : ""

  return (
    <>
      <div className="flex shrink-0 justify-end px-4 pt-4">
        <PinterestTileSizeToggle pinterestTileSize={pinterestTileSize} onPinterestTileSizeChange={onPinterestTileSizeChange} />
      </div>
      <ScrollArea ref={scrollAreaRef} className="min-h-0 flex-1 p-4">
        {hasRequestedList ? null : (
          <div className="flex flex-col items-center gap-4 px-4 py-12 text-center">
            <PinterestSearchIllustration />
            <p className="max-w-reading text-body-lg text-outline">{messages.beforeFirstRequest}</p>
          </div>
        )}
        {isShowingFirstResults ? <p role="status" className="text-body-md text-outline">{messages.loadingFirstBatch}</p> : null}
        {firstBatchErrorMessage === null ? null : (
          <ErrorMessage message={firstBatchErrorMessage} onRetry={onRetryFirstBatch} />
        )}
        {hasNoResults ? <p className="text-body-md text-outline">{messages.noPictures}</p> : null}
        {pins.length === 0 ? null : (
          <div aria-label={messages.gridLabel} className={`transition-opacity duration-short ease-standard ${gridDimClassName}`}>
            <MasonryPhotoAlbum<PinPhoto>
              photos={pins.map(buildPinPhoto)}
              columns={(gridWidthPx) => pinterestColumnCountFor(gridWidthPx, pinterestTileSize)}
              spacing={PINTEREST_TILE_SPACING_PX}
              render={{
                photo: (_photoProps, { photo }) => (
                  <PinterestPinTile
                    key={photo.key}
                    pin={photo.pin}
                    isSaving={savingPinIds.has(photo.pin.pin_id)}
                    onOpenMenu={(menuPin, position) => setOpenPinMenu({ pin: menuPin, position })}
                    onOpenPreview={setPreviewedPin}
                  />
                ),
              }}
            />
          </div>
        )}
        {isLoadingMore ? (
          <p role="status" className="flex items-center justify-center gap-2 py-4 text-body-md text-outline">
            <MaterialIcon size="md" name="progress_activity" className="animate-spin text-primary" />
            Loading more pictures…
          </p>
        ) : null}
        {loadMoreErrorMessage === null ? null : (
          <div className="pt-4">
            <ErrorMessage message={loadMoreErrorMessage} onRetry={() => void loadMorePins()} />
          </div>
        )}
        {pins.length > 0 && !hasMorePins ? (
          <p className="py-4 text-center text-body-sm text-outline">{messages.endOfList}</p>
        ) : null}
        {isBottomMarkerShown ? <div ref={bottomMarkerRef} aria-hidden="true" className="h-px" /> : null}
      </ScrollArea>
      <AnimatePresence>
        {openPinMenu === null ? null : (
          <PinterestPinMenu
            key="pinterest-pin-menu"
            planId={planId}
            position={openPinMenu.position}
            findSimilarUnavailableReason={findSimilarUnavailableReasonFor(openPinMenu.pin)}
            onFindSimilar={() => findSimilarToPin(openPinMenu.pin)}
            onSaveImage={() => void saveImageToComputer(openPinMenu.pin)}
            onSelectDestination={(destination) => savePinToDestination(openPinMenu.pin, destination)}
            onClose={() => setOpenPinMenu(null)}
          />
        )}
      </AnimatePresence>
      <AnimatePresence>
        {previewedPin === null ? null : (
          <PinterestPinPreview
            key="pinterest-pin-preview"
            pin={previewedPin}
            findSimilarUnavailableReason={canFindSimilar ? null : `${MAXIMUM_SIMILAR_PANEL_COUNT} panels open`}
            onFindSimilar={() => findSimilarToPin(previewedPin)}
            onOpenMenu={(position) => setOpenPinMenu({ pin: previewedPin, position })}
            isMenuOpen={openPinMenu !== null}
            onClose={() => setPreviewedPin(null)}
          />
        )}
      </AnimatePresence>
    </>
  )
}
