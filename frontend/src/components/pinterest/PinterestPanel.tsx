import { AnimatePresence } from "motion/react"
import { useState, type FormEvent } from "react"
import type { PinterestPin } from "../../api/pinterestTypes.ts"
import { usePersistedPinterestTileSize } from "../../hooks/usePersistedPinterestTileSize.ts"
import type { usePinterestSearch } from "../../hooks/usePinterestSearch.ts"
import {
  canOpenAnotherSimilarPanel,
  closeTopSimilarPanelOf,
  openSimilarPanelOn,
  type SimilarPanelStack,
} from "../../moodboard/pinterestSimilarStack.ts"
import { PinterestPinGrid, type PinGridMessages } from "./PinterestPinGrid.tsx"
import { PinterestSearchBox } from "./PinterestSearchBox.tsx"
import { SimilarPinsPanel } from "./SimilarPinsPanel.tsx"

type PinterestPanelProps = {
  // The plan on screen. Pins are saved to this plan's mood board.
  planId: string
  search: ReturnType<typeof usePinterestSearch>
}

// The Pinterest tab of the session drawer: a search box and the grid of pictures
// Pinterest's public search finds (`PinterestPinGrid`). "Find similar" in a picture's
// menu opens a `SimilarPinsPanel` on top of the tab, and from a picture in that panel
// another one on top of it, up to ten. The back arrow of a panel closes it and shows
// the panel directly beneath. Panels beneath stay mounted, so going back finds their
// pictures and scroll place as they were.
//
// The search runs when Enter is pressed or an earlier search is picked from the list
// under the box (`PinterestSearchBox`). The words, the last twenty searches and the
// pictures live in `usePinterestSearch`, called by the parent, so they are still here
// when the person switches to another tab and comes back. The open panels are kept
// here and close when the person leaves the tab. The picture size (small, medium or
// large) is kept here too, in `usePersistedPinterestTileSize`, so the search and every
// panel on top of it draw their pictures at the same size.
export function PinterestPanel({ planId, search }: PinterestPanelProps) {
  const {
    draftQuery,
    setDraftQuery,
    searchedQuery,
    searchHistory,
    pinBatches,
    searchForQuery,
    searchForDraftQuery,
    forgetSearch,
  } = search
  const { pinterestTileSize, changePinterestTileSize } = usePersistedPinterestTileSize()
  const [similarPanelStack, setSimilarPanelStack] = useState<SimilarPanelStack>([])
  const hasSimilarPanelOpen = similarPanelStack.length > 0
  const canFindSimilar = canOpenAnotherSimilarPanel(similarPanelStack)

  function submitSearch(submitEvent: FormEvent<HTMLFormElement>) {
    submitEvent.preventDefault()
    void searchForDraftQuery()
  }

  function openSimilarPanel(pin: PinterestPin) {
    setSimilarPanelStack((currentStack) => openSimilarPanelOn(currentStack, pin))
  }

  const searchMessages: PinGridMessages = {
    beforeFirstRequest: "Search Pinterest's public pins for the look, the pose, or the light you are after.",
    loadingFirstBatch: "Searching Pinterest…",
    noPictures: `No pictures found for “${searchedQuery ?? ""}”.`,
    endOfList: "That is everything Pinterest has for this search.",
    gridLabel: `Pinterest pictures for ${searchedQuery ?? ""}`,
  }

  return (
    <div className="@container/page relative flex min-h-0 flex-1 flex-col">
      {/* While a similar-pictures panel covers the search, the search cannot be reached. */}
      <div className="flex min-h-0 flex-1 flex-col" inert={hasSimilarPanelOpen}>
        <form role="search" className="flex shrink-0 flex-col gap-2 border-b border-surface-container-high/60 p-4" onSubmit={submitSearch}>
          <PinterestSearchBox
            draftQuery={draftQuery}
            onDraftQueryChange={setDraftQuery}
            searchHistory={searchHistory}
            onSearchFromHistory={(query) => void searchForQuery(query)}
            onForgetSearch={forgetSearch}
          />
          <p className="text-body-sm text-outline">
            Press Enter to search. Drag a picture onto the Moodboard tab, or right-click it to save it to a folder or find similar pictures.
          </p>
        </form>
        <PinterestPinGrid
          planId={planId}
          pinBatches={pinBatches}
          messages={searchMessages}
          pinterestTileSize={pinterestTileSize}
          onPinterestTileSizeChange={changePinterestTileSize}
          hasRequestedList={searchedQuery !== null}
          isShown={!hasSimilarPanelOpen}
          onRetryFirstBatch={() => void searchForDraftQuery()}
          onFindSimilar={openSimilarPanel}
          canFindSimilar={canFindSimilar}
        />
      </div>
      <AnimatePresence>
        {similarPanelStack.map((sourcePin, stackIndex) => (
          <SimilarPinsPanel
            key={`${stackIndex}-${sourcePin.pin_id}`}
            planId={planId}
            sourcePin={sourcePin}
            pinterestTileSize={pinterestTileSize}
            onPinterestTileSizeChange={changePinterestTileSize}
            panelNumber={stackIndex + 1}
            isTopPanel={stackIndex === similarPanelStack.length - 1}
            onBack={() => setSimilarPanelStack(closeTopSimilarPanelOf)}
            onFindSimilar={openSimilarPanel}
            canFindSimilar={canFindSimilar}
          />
        ))}
      </AnimatePresence>
    </div>
  )
}
