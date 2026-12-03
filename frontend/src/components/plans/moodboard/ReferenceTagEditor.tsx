import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react"
import { MAX_TAG_LENGTH, MAX_TAGS_PER_REFERENCE } from "../../../api/planReferenceTypes.ts"
import { addTypedTag, cleanTypedTag, filterTagSuggestions } from "../../../moodboard/moodboardTags.ts"
import { Button } from "../../Button.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"

type ReferenceTagEditorProps = {
  // The picture's tags as they are on the board now.
  tags: string[]
  // Every tag used anywhere on the board, offered as suggestions while typing so
  // the same word is spelled the same way on every picture.
  suggestedTags: string[]
  // Saves the whole new list of tags and resolves to the error sentence to show
  // here, or null when it worked.
  onChangeTags: (tags: string[]) => Promise<string | null>
  // True to start with the text field open and focused, when the picture's
  // right-click menu asked for a new tag.
  isEntryOpenAtStart?: boolean
}

// The tags of one picture: a chip for each tag with an x button to remove it,
// followed by an "Add tag" button.
//
// Pressing "Add tag" turns it into a text field. While the person types, the
// list below the field shows the tags already used on the board that contain
// the typed text (`filterTagSuggestions`). Enter, or a comma, saves the typed
// word, or the suggestion picked with the arrow keys, and the field stays open
// and empty for the next tag. Enter on an empty field, Escape, or moving focus
// elsewhere closes the field. Each add or remove is saved at once, with no
// separate Save button, because a tag is one short word.
//
// What is typed is cleaned by `addTypedTag` before it is sent, so the chip shows
// the tag as the API will store it, and a tag that the API would refuse (too
// long, or a ninth tag) is explained here instead of failing after a round trip.
export function ReferenceTagEditor({
  tags,
  suggestedTags,
  onChangeTags,
  isEntryOpenAtStart = false,
}: ReferenceTagEditorProps) {
  const [isEntryOpen, setIsEntryOpen] = useState(isEntryOpenAtStart)
  const [typedTag, setTypedTag] = useState("")
  // The suggestion the arrow keys are on, or -1 while none is picked. Enter then
  // saves the typed text.
  const [highlightedSuggestionIndex, setHighlightedSuggestionIndex] = useState(-1)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const entryInputRef = useRef<HTMLInputElement>(null)
  // A second Enter while the first save is still running would send the same tag twice.
  const isSavingTagRef = useRef(false)
  const suggestionListId = useId()

  const tagSuggestions = filterTagSuggestions(suggestedTags, tags, typedTag)
  const hasReachedTagLimit = tags.length >= MAX_TAGS_PER_REFERENCE
  const highlightedSuggestionElementId =
    highlightedSuggestionIndex >= 0 ? `${suggestionListId}-${highlightedSuggestionIndex}` : undefined

  // Puts the cursor in the field as soon as it appears, so one click on "Add tag" is enough to start typing.
  useEffect(() => {
    if (isEntryOpen) {
      entryInputRef.current?.focus()
    }
  }, [isEntryOpen])

  // Keeps the suggestion the arrow keys are on inside the visible part of the scrolling list.
  useEffect(() => {
    if (highlightedSuggestionElementId !== undefined) {
      document.getElementById(highlightedSuggestionElementId)?.scrollIntoView({ block: "nearest" })
    }
  }, [highlightedSuggestionElementId])

  function closeEntry() {
    setIsEntryOpen(false)
    setTypedTag("")
    setHighlightedSuggestionIndex(-1)
    setErrorMessage(null)
  }

  async function saveTags(nextTags: string[]) {
    setErrorMessage(await onChangeTags(nextTags))
  }

  async function addTag(tagText: string) {
    if (isSavingTagRef.current) {
      return
    }
    if (cleanTypedTag(tagText) === "") {
      closeEntry()
      return
    }
    const additionResult = addTypedTag(tags, tagText)
    if (additionResult.kind === "refused") {
      setErrorMessage(additionResult.message)
      return
    }
    if (additionResult.kind === "ignored") {
      setTypedTag("")
      setHighlightedSuggestionIndex(-1)
      return
    }
    isSavingTagRef.current = true
    const saveErrorMessage = await onChangeTags(additionResult.tags)
    isSavingTagRef.current = false
    setErrorMessage(saveErrorMessage)
    if (saveErrorMessage !== null) {
      return
    }
    setTypedTag("")
    setHighlightedSuggestionIndex(-1)
    if (additionResult.tags.length >= MAX_TAGS_PER_REFERENCE) {
      closeEntry()
    }
  }

  function moveHighlightedSuggestion(step: 1 | -1) {
    if (tagSuggestions.length === 0) {
      return
    }
    const nextIndex = highlightedSuggestionIndex + step
    if (nextIndex >= tagSuggestions.length) {
      setHighlightedSuggestionIndex(0)
    } else if (nextIndex < 0) {
      setHighlightedSuggestionIndex(tagSuggestions.length - 1)
    } else {
      setHighlightedSuggestionIndex(nextIndex)
    }
  }

  function handleKeyDown(keyEvent: KeyboardEvent<HTMLInputElement>) {
    if (keyEvent.key === "Enter") {
      keyEvent.preventDefault()
      const highlightedSuggestion = tagSuggestions[highlightedSuggestionIndex]
      void addTag(highlightedSuggestion ?? typedTag)
      return
    }
    if (keyEvent.key === ",") {
      keyEvent.preventDefault()
      void addTag(typedTag)
      return
    }
    if (keyEvent.key === "ArrowDown" || keyEvent.key === "ArrowUp") {
      keyEvent.preventDefault()
      moveHighlightedSuggestion(keyEvent.key === "ArrowDown" ? 1 : -1)
      return
    }
    if (keyEvent.key === "Escape") {
      // Without this the details dialog around the field would close too.
      keyEvent.stopPropagation()
      closeEntry()
    }
  }

  return (
    <div className="flex flex-col gap-2">
      <ul className="flex flex-wrap items-center gap-2" aria-label="Tags">
        {tags.map((tag) => (
          <li
            key={tag}
            className="flex h-control-sm items-center gap-1 rounded-full bg-surface-container-high pr-1 pl-3 text-label-lg text-on-surface"
          >
            {tag}
            <Button
              type="button"
              aria-label={`Remove tag ${tag}`}
              className="inline-flex cursor-pointer rounded-full p-1 text-on-surface-variant transition-colors hover:bg-surface-container-highest hover:text-on-surface"
              onClick={() => void saveTags(tags.filter((currentTag) => currentTag !== tag))}
            >
              <MaterialIcon size="sm" name="close" />
            </Button>
          </li>
        ))}
        {hasReachedTagLimit ? null : (
          <li className="relative">
            {isEntryOpen ? (
              <div className="flex h-control-sm items-center gap-1 rounded-full bg-surface-container-high pr-3 pl-2 ring-2 ring-primary">
                <MaterialIcon size="sm" name="add" className="text-primary" />
                <input
                  ref={entryInputRef}
                  type="text"
                  role="combobox"
                  aria-label="Add a tag"
                  aria-expanded={tagSuggestions.length > 0}
                  aria-controls={suggestionListId}
                  aria-autocomplete="list"
                  aria-activedescendant={highlightedSuggestionElementId}
                  value={typedTag}
                  maxLength={MAX_TAG_LENGTH + 1}
                  placeholder="Add tag"
                  className="w-40 bg-transparent text-label-lg text-on-surface placeholder:text-outline focus:outline-none"
                  onChange={(changeEvent) => {
                    setTypedTag(changeEvent.target.value)
                    setHighlightedSuggestionIndex(-1)
                    setErrorMessage(null)
                  }}
                  onKeyDown={handleKeyDown}
                  onBlur={closeEntry}
                />
              </div>
            ) : (
              <Button
                type="button"
                className="flex h-control-sm cursor-pointer items-center gap-1 rounded-full bg-surface-container-high pr-3 pl-2 text-label-lg text-primary transition-colors hover:bg-surface-container-highest"
                onClick={() => setIsEntryOpen(true)}
              >
                <MaterialIcon size="sm" name="add" />
                Add tag
              </Button>
            )}
            {isEntryOpen && tagSuggestions.length > 0 ? (
              <ul
                id={suggestionListId}
                role="listbox"
                aria-label="Tags already used on this board"
                // Keeps focus in the field when a row is pressed. Otherwise the field
                // would lose focus first, close, and remove the row before it is clicked.
                onMouseDown={(mouseEvent) => mouseEvent.preventDefault()}
                className="absolute top-full left-0 layer-menu mt-2 flex max-h-48 w-56 flex-col overflow-y-auto rounded-shape-md border border-surface-container-high/60 bg-surface-container-high py-2 shadow-floating"
              >
                {tagSuggestions.map((suggestedTag, suggestionIndex) => (
                  <li
                    key={suggestedTag}
                    id={`${suggestionListId}-${suggestionIndex}`}
                    role="option"
                    aria-selected={suggestionIndex === highlightedSuggestionIndex}
                    className={`cursor-pointer px-4 py-2 text-body-lg text-on-surface transition-colors hover:bg-surface-container ${
                      suggestionIndex === highlightedSuggestionIndex ? "bg-surface-container" : ""
                    }`}
                    onClick={() => void addTag(suggestedTag)}
                  >
                    {suggestedTag}
                  </li>
                ))}
              </ul>
            ) : null}
          </li>
        )}
      </ul>
      {errorMessage === null ? null : (
        <p role="alert" className="text-label-md text-error">
          {errorMessage}
        </p>
      )}
    </div>
  )
}
