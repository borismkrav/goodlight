import { useState } from "react"
import { searchPinterestPins } from "../api/pinterestClient.ts"
import { recordSearchInHistory, removeSearchFromHistory } from "../moodboard/pinterestSearchHistory.ts"
import { usePinBatches } from "./usePinBatches.ts"

// The Pinterest panel's search: the words in the box, the words last searched, the last
// twenty searches (`searchHistory`, newest first), and the pictures found. The search runs
// when the person presses Enter or picks a search from the history, and not on every
// keystroke, because each search is a request to Pinterest. Reading the pictures in
// batches (the first batch, then more on scrolling) is `usePinBatches`.
//
// The history lives only in this hook's memory. It is not sent to the server, and it is
// empty again after the page is reloaded.
//
// The panel's parent calls this and passes the result down, so the words, the history, and
// the pictures stay while the person switches to another drawer tab and back.
export function usePinterestSearch() {
  const [draftQuery, setDraftQuery] = useState("")
  const [searchedQuery, setSearchedQuery] = useState<string | null>(null)
  const [searchHistory, setSearchHistory] = useState<readonly string[]>([])
  const pinBatches = usePinBatches()

  async function searchForQuery(rawQuery: string): Promise<void> {
    const query = rawQuery.trim()
    if (query === "") {
      return
    }
    setDraftQuery(query)
    setSearchedQuery(query)
    setSearchHistory((currentHistory) => recordSearchInHistory(currentHistory, query))
    await pinBatches.loadFirstBatch(
      (offset, pinCount, signal) => searchPinterestPins(query, offset, pinCount, signal),
      "Pinterest could not be searched.",
    )
  }

  function searchForDraftQuery(): Promise<void> {
    return searchForQuery(draftQuery)
  }

  function forgetSearch(query: string) {
    setSearchHistory((currentHistory) => removeSearchFromHistory(currentHistory, query))
  }

  return {
    draftQuery,
    setDraftQuery,
    searchedQuery,
    searchHistory,
    pinBatches,
    searchForQuery,
    searchForDraftQuery,
    forgetSearch,
  }
}
