import { useEffect, useId, useState, type KeyboardEvent } from "react"
import { isRequestCancelled } from "../api/apiClient.ts"
import { textInputBoxClassName, TEXT_INPUT_CLASS_NAME } from "../pages/settings/settingsTextInputClassNames.ts"
import { Button } from "./Button.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"

// The API answers nothing under two characters, so no request is sent for less.
const MINIMUM_QUERY_LENGTH = 2
// Waits this long after the last key press before searching, so typing
// "Miami" sends one request and not five.
const SEARCH_DELAY_MS = 250

type SuggestionSearchStatus = "idle" | "searching" | "found" | "failed"

type PlaceSearchComboboxProps<Suggestion> = {
  inputId: string
  placeholder: string
  // The suggestion picked so far, or null. Its label is shown while the box is
  // not being typed in.
  selectedSuggestion: Suggestion | null
  onSelectedSuggestionChange: (selectedSuggestion: Suggestion | null) => void
  // Asks the server for the suggestions that match the text typed so far. The
  // signal is aborted when a newer search replaces this one. It must keep the same
  // identity between renders, such as a function imported from a client module,
  // because a new function restarts the search.
  searchSuggestions: (queryText: string, signal: AbortSignal) => Promise<Suggestion[]>
  suggestionLabelOf: (suggestion: Suggestion) => string
  clearButtonLabel: string
  noMatchesText: string
  searchFailedText: string
  // Optional. Builds a choice that keeps the typed text as it is, for a real
  // place the search does not know. It is listed after the found suggestions,
  // or left out when it returns null.
  buildTypedTextSuggestion?: (typedText: string, foundSuggestions: Suggestion[]) => Suggestion | null
}

// A search box that lists place suggestions under the text as the person types.
// The home city box on the settings page and the Enter Location box on the plan
// Overview share it, so both wait the same time after typing, cancel an outdated
// search, and move through the list with the arrow keys the same way. Only a
// picked suggestion becomes the selected value, because the server stores a
// place's city, state, and country as separate columns, and only a search result
// has them split correctly. A box that passes `buildTypedTextSuggestion` also
// lists a "Use what I typed" choice, which keeps the typed text and borrows those
// columns from a search result. Leaving the box without
// picking puts the selected suggestion's label back; leaving it empty, or
// pressing the clear button, removes the selection.
export function PlaceSearchCombobox<Suggestion>({
  inputId,
  placeholder,
  selectedSuggestion,
  onSelectedSuggestionChange,
  searchSuggestions,
  suggestionLabelOf,
  clearButtonLabel,
  noMatchesText,
  searchFailedText,
  buildTypedTextSuggestion,
}: PlaceSearchComboboxProps<Suggestion>) {
  const suggestionListId = useId()
  const [isEditing, setIsEditing] = useState(false)
  const [queryText, setQueryText] = useState("")
  const [suggestions, setSuggestions] = useState<Suggestion[]>([])
  const [searchStatus, setSearchStatus] = useState<SuggestionSearchStatus>("idle")
  const [highlightedSuggestionIndex, setHighlightedSuggestionIndex] = useState(0)

  const trimmedQueryText = queryText.trim()
  const isQueryLongEnough = trimmedQueryText.length >= MINIMUM_QUERY_LENGTH

  useEffect(() => {
    if (!isEditing || !isQueryLongEnough) {
      return
    }
    const abortController = new AbortController()
    const searchTimeoutId = window.setTimeout(() => {
      setSearchStatus("searching")
      searchSuggestions(trimmedQueryText, abortController.signal)
        .then((foundSuggestions) => {
          setSuggestions(foundSuggestions)
          setHighlightedSuggestionIndex(0)
          setSearchStatus("found")
        })
        .catch((error: unknown) => {
          if (isRequestCancelled(error)) {
            return
          }
          setSuggestions([])
          setSearchStatus("failed")
        })
    }, SEARCH_DELAY_MS)
    return () => {
      window.clearTimeout(searchTimeoutId)
      abortController.abort()
    }
  }, [isEditing, isQueryLongEnough, trimmedQueryText, searchSuggestions])

  function startEditing(typedText: string) {
    setIsEditing(true)
    setQueryText(typedText)
    if (typedText.trim().length < MINIMUM_QUERY_LENGTH) {
      setSuggestions([])
      setSearchStatus("idle")
    }
  }

  function stopEditing() {
    setIsEditing(false)
    setSuggestions([])
    setSearchStatus("idle")
  }

  function pickSuggestion(pickedSuggestion: Suggestion) {
    onSelectedSuggestionChange(pickedSuggestion)
    stopEditing()
  }

  function finishEditingOnBlur() {
    if (isEditing && trimmedQueryText === "") {
      onSelectedSuggestionChange(null)
    }
    stopEditing()
  }

  const typedTextSuggestion =
    searchStatus === "found" && buildTypedTextSuggestion !== undefined
      ? buildTypedTextSuggestion(trimmedQueryText, suggestions)
      : null
  const listedSuggestions = typedTextSuggestion === null ? suggestions : [...suggestions, typedTextSuggestion]

  function moveHighlightOrPick(event: KeyboardEvent<HTMLInputElement>) {
    const lastSuggestionIndex = listedSuggestions.length - 1
    if (event.key === "ArrowDown" && lastSuggestionIndex >= 0) {
      event.preventDefault()
      setHighlightedSuggestionIndex(Math.min(highlightedSuggestionIndex + 1, lastSuggestionIndex))
      return
    }
    if (event.key === "ArrowUp" && lastSuggestionIndex >= 0) {
      event.preventDefault()
      setHighlightedSuggestionIndex(Math.max(highlightedSuggestionIndex - 1, 0))
      return
    }
    if (event.key === "Enter" && lastSuggestionIndex >= 0) {
      event.preventDefault()
      pickSuggestion(listedSuggestions[highlightedSuggestionIndex])
      return
    }
    if (event.key === "Escape" && isEditing) {
      // The dialog this box can sit in closes on Escape too, so the key is
      // stopped here and only the list closes.
      event.stopPropagation()
      stopEditing()
    }
  }

  const isSuggestionListOpen = isEditing && isQueryLongEnough && searchStatus !== "idle"
  const shownText = isEditing
    ? queryText
    : selectedSuggestion === null
      ? ""
      : suggestionLabelOf(selectedSuggestion)
  const canClearSelection = !isEditing && selectedSuggestion !== null

  return (
    <div className="relative">
      <div className={`${textInputBoxClassName()} gap-3`}>
        <MaterialIcon size="md" name="location_on" className="text-primary" />
        <input
          id={inputId}
          type="text"
          role="combobox"
          autoComplete="off"
          aria-expanded={isSuggestionListOpen}
          aria-controls={suggestionListId}
          aria-autocomplete="list"
          aria-activedescendant={
            isSuggestionListOpen && listedSuggestions.length > 0
              ? `${suggestionListId}-${highlightedSuggestionIndex}`
              : undefined
          }
          placeholder={placeholder}
          value={shownText}
          onChange={(event) => startEditing(event.target.value)}
          onBlur={finishEditingOnBlur}
          onKeyDown={moveHighlightOrPick}
          className={TEXT_INPUT_CLASS_NAME}
        />
        {canClearSelection ? (
          <Button
            type="button"
            aria-label={clearButtonLabel}
            onClick={() => onSelectedSuggestionChange(null)}
            className="flex cursor-pointer items-center text-outline transition-colors hover:text-on-surface"
          >
            <MaterialIcon size="md" name="close" />
          </Button>
        ) : null}
      </div>
      {isSuggestionListOpen ? (
        <ul
          id={suggestionListId}
          role="listbox"
          className="absolute top-full right-0 left-0 layer-menu mt-2 overflow-hidden rounded-shape-sm border border-surface-container-high bg-surface-container p-1 shadow-floating"
        >
          {searchStatus === "searching" && suggestions.length === 0 ? (
            <li className="px-3 py-2 text-body-md text-on-surface-variant">Searching…</li>
          ) : null}
          {searchStatus === "failed" ? <li className="px-3 py-2 text-body-md text-error">{searchFailedText}</li> : null}
          {searchStatus === "found" && suggestions.length === 0 ? (
            <li className="px-3 py-2 text-body-md text-on-surface-variant">{noMatchesText}</li>
          ) : null}
          {listedSuggestions.map((suggestion, suggestionIndex) => {
            const isHighlighted = suggestionIndex === highlightedSuggestionIndex
            const isTypedTextSuggestion = suggestion === typedTextSuggestion
            const suggestionLabel = suggestionLabelOf(suggestion)
            return (
              <li
                key={`${suggestionLabel}-${suggestionIndex}`}
                id={`${suggestionListId}-${suggestionIndex}`}
                role="option"
                aria-selected={isHighlighted}
                // A mouse press would blur the input before the click lands,
                // and the blur would close this list, so the default is stopped.
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => pickSuggestion(suggestion)}
                onMouseEnter={() => setHighlightedSuggestionIndex(suggestionIndex)}
                className={`cursor-pointer rounded-shape-sm px-3 py-2 text-body-md ${isHighlighted ? "bg-surface-container-high text-on-surface" : "text-on-surface-variant"} ${isTypedTextSuggestion ? "mt-1 flex items-start gap-2 border-t border-outline-variant/40" : ""}`}
              >
                {isTypedTextSuggestion ? (
                  <>
                    <MaterialIcon size="md" name="edit_location_alt" className="text-primary" />
                    <span className="flex flex-col">
                      <span>Use “{trimmedQueryText}” as typed</span>
                      <span className="text-body-sm text-on-surface-variant">
                        Placed on the map at {suggestionLabelOf(suggestions[0])}
                      </span>
                    </span>
                  </>
                ) : (
                  suggestionLabel
                )}
              </li>
            )
          })}
        </ul>
      ) : null}
    </div>
  )
}
