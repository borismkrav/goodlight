import { useRef, useState, type FocusEvent, type KeyboardEvent } from "react"
import { filterHistoryByTypedWords } from "../../moodboard/pinterestSearchHistory.ts"
import { Button } from "../Button.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { SearchInput } from "../SearchInput.tsx"
import { TruncatedText } from "../TruncatedText.tsx"

type PinterestSearchBoxProps = {
  draftQuery: string
  onDraftQueryChange: (draftQuery: string) => void
  // The earlier searches, newest first.
  searchHistory: readonly string[]
  // Runs the search for an entry the person picked from the list.
  onSearchFromHistory: (query: string) => void
  // Removes one entry from the history.
  onForgetSearch: (query: string) => void
}

const HISTORY_OPTION_ATTRIBUTE = "data-history-option"

// The Pinterest panel's search box with the list of earlier searches under it, the way a
// web search box lists its recent searches. The list opens when the box is focused or
// typed in, and shows the entries that contain the typed words (all of them while the box
// is empty). Picking an entry searches for it, and the "×" on an entry removes it from the
// history. Enter in the box searches for the typed words, as the form around this
// component does, and closes the list.
//
// The keyboard works like the other dropdowns in the app: Arrow Down in the box moves
// focus onto the first entry, the arrow keys move between entries, Enter on an entry picks
// it, and Escape closes the list and puts focus back in the box. The list also closes when
// focus leaves this component. An entry is a real button, so Enter and Space need no code.
export function PinterestSearchBox({
  draftQuery,
  onDraftQueryChange,
  searchHistory,
  onSearchFromHistory,
  onForgetSearch,
}: PinterestSearchBoxProps) {
  const [isHistoryOpen, setIsHistoryOpen] = useState(false)
  const searchBoxRef = useRef<HTMLDivElement>(null)

  const matchingHistory = filterHistoryByTypedWords(searchHistory, draftQuery)
  const isHistoryListShown = isHistoryOpen && matchingHistory.length > 0

  function listHistoryOptionButtons(): HTMLButtonElement[] {
    return Array.from(searchBoxRef.current?.querySelectorAll<HTMLButtonElement>(`[${HISTORY_OPTION_ATTRIBUTE}]`) ?? [])
  }

  function focusSearchInput() {
    searchBoxRef.current?.querySelector<HTMLInputElement>("input")?.focus()
  }

  function changeDraftQuery(typedQuery: string) {
    onDraftQueryChange(typedQuery)
    setIsHistoryOpen(true)
  }

  function pickHistoryEntry(entry: string) {
    setIsHistoryOpen(false)
    onSearchFromHistory(entry)
    focusSearchInput()
  }

  function forgetHistoryEntry(entry: string) {
    onForgetSearch(entry)
    focusSearchInput()
  }

  // Focus moving between the box and its entries stays inside this component, and must
  // not open or close the list: picking an entry moves focus back to the box, and the list
  // has to stay closed after that.
  function openHistoryWhenFocusEnters(focusEvent: FocusEvent<HTMLDivElement>) {
    const isFocusEntering = !focusEvent.currentTarget.contains(focusEvent.relatedTarget)
    if (isFocusEntering) {
      setIsHistoryOpen(true)
    }
  }

  function closeHistoryWhenFocusLeaves(focusEvent: FocusEvent<HTMLDivElement>) {
    const isFocusLeaving = !focusEvent.currentTarget.contains(focusEvent.relatedTarget)
    if (isFocusLeaving) {
      setIsHistoryOpen(false)
    }
  }

  function handleKeyDown(keyEvent: KeyboardEvent<HTMLDivElement>) {
    if (keyEvent.key === "Enter" && keyEvent.target instanceof HTMLInputElement) {
      // The form around the box runs the search; only the list needs closing.
      setIsHistoryOpen(false)
      return
    }
    if (!isHistoryListShown) {
      return
    }
    if (keyEvent.key === "Escape") {
      // The session drawer closes on Escape too, so the key is stopped here.
      keyEvent.stopPropagation()
      setIsHistoryOpen(false)
      focusSearchInput()
      return
    }
    const optionButtons = listHistoryOptionButtons()
    const focusedOptionIndex = optionButtons.findIndex((optionButton) => optionButton === document.activeElement)
    const lastOptionIndex = optionButtons.length - 1
    const nextOptionIndexByKey: Record<string, number> = {
      ArrowDown: Math.min(focusedOptionIndex + 1, lastOptionIndex),
      ArrowUp: focusedOptionIndex - 1,
    }
    const nextOptionIndex = nextOptionIndexByKey[keyEvent.key]
    if (nextOptionIndex === undefined) {
      return
    }
    keyEvent.preventDefault()
    if (nextOptionIndex < 0) {
      focusSearchInput()
      return
    }
    optionButtons[nextOptionIndex]?.focus()
  }

  return (
    // The keyboard and focus handlers are on the wrapper because focus and keys from the
    // box and from the entries both bubble up to it.
    <div
      ref={searchBoxRef}
      className="relative"
      onFocus={openHistoryWhenFocusEnters}
      onBlur={closeHistoryWhenFocusLeaves}
      onKeyDown={handleKeyDown}
    >
      <SearchInput
        isFullWidth
        searchText={draftQuery}
        onSearchTextChange={changeDraftQuery}
        placeholder="Search Pinterest"
        ariaLabel="Search Pinterest"
      />
      {isHistoryListShown && (
        <ul
          aria-label="Recent searches"
          // A mouse press on the list would blur the box before the click lands, and the
          // blur would close the list, so the press's default is stopped.
          onMouseDown={(mouseEvent) => mouseEvent.preventDefault()}
          className="absolute top-full right-0 left-0 layer-menu mt-2 overflow-hidden rounded-shape-md border border-surface-container-high bg-surface-container p-1 shadow-floating"
        >
          {matchingHistory.map((entry) => (
            <li
              key={entry}
              className="flex items-center rounded-shape-sm focus-within:bg-surface-container-high hover:bg-surface-container-high"
            >
              <Button
                type="button"
                {...{ [HISTORY_OPTION_ATTRIBUTE]: "" }}
                className="flex min-w-0 flex-1 cursor-pointer items-center gap-3 px-3 py-2 text-left text-body-md text-on-surface focus:outline-none"
                onClick={() => pickHistoryEntry(entry)}
              >
                <MaterialIcon size="md" name="history" className="shrink-0 text-outline" />
                <TruncatedText text={entry} className="min-w-0 flex-1" />
              </Button>
              <Button
                type="button"
                aria-label={`Remove “${entry}” from recent searches`}
                className="mr-2 flex size-control-sm shrink-0 cursor-pointer items-center justify-center rounded-shape-sm text-outline transition-colors hover:text-primary focus-visible:text-primary"
                onClick={() => forgetHistoryEntry(entry)}
              >
                <MaterialIcon size="sm" name="close" />
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
