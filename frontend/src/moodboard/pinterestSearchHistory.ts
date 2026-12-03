// The Pinterest search box's history: the words the person searched for, newest first,
// the way a web search box lists its recent searches. The history is only a list of
// strings kept in memory by `usePinterestSearch`; nothing is saved to the server or the
// browser, so a reload starts it empty.

// The most searches the history keeps. A search past the limit pushes the oldest one out.
export const MAXIMUM_SEARCH_HISTORY_COUNT = 20

// The history one search later. The search moves to the top, and an earlier entry for the
// same words is dropped, so the words appear once. "Sunset" and "sunset" count as the same
// words, and the spelling just typed is the one kept. Words that are empty after trimming
// are not a search, so the history is returned as it is.
export function recordSearchInHistory(history: readonly string[], query: string): readonly string[] {
  const trimmedQuery = query.trim()
  if (trimmedQuery === "") {
    return history
  }
  const entriesForOtherWords = removeSearchFromHistory(history, trimmedQuery)
  return [trimmedQuery, ...entriesForOtherWords].slice(0, MAXIMUM_SEARCH_HISTORY_COUNT)
}

// The history without the entry for `query` (compared ignoring capital letters), for the
// "×" button on an entry.
export function removeSearchFromHistory(history: readonly string[], query: string): readonly string[] {
  const queryInLowerCase = query.trim().toLowerCase()
  return history.filter((entry) => entry.toLowerCase() !== queryInLowerCase)
}

// The entries to list under the box while the person types: those that contain the typed
// words, ignoring capital letters, in history order (newest first). Nothing typed lists
// every entry. Words with only spaces count as nothing typed.
export function filterHistoryByTypedWords(history: readonly string[], typedWords: string): readonly string[] {
  const typedWordsInLowerCase = typedWords.trim().toLowerCase()
  if (typedWordsInLowerCase === "") {
    return history
  }
  return history.filter((entry) => entry.toLowerCase().includes(typedWordsInLowerCase))
}
