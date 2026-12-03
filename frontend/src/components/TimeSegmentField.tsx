import { useEffect, useId, useRef, useState, type FocusEvent, type KeyboardEvent } from "react"
import { Button } from "./Button.tsx"

type TimeSegmentFieldProps = {
  ariaLabel: string
  // The text the box holds now, or "" when it is empty.
  text: string
  // The rows of the list, such as "00", "05", ... "55".
  options: string[]
  widthClassName: string
  isDisabled: boolean
  // True for the text-sized look used inside a line of facts: the same size and
  // weight as the surrounding text instead of the larger form-field text.
  isCompact?: boolean
  // Called with the text the person typed or the row they picked. The caller
  // decides whether it is valid. When it is not, the caller keeps its old text,
  // so the box goes back to what it showed before.
  onCommitText: (committedText: string) => void
}

// What an empty box shows, so the person sees where to type.
const EMPTY_SEGMENT_PLACEHOLDER = "--"

// How a typed text is compared with a row, so "5" finds the row "05".
function sameNumberOrText(typedText: string, optionText: string): boolean {
  const typedNumber = Number(typedText)
  const typedTextIsNumber = typedText.trim() !== "" && !Number.isNaN(typedNumber)
  if (typedTextIsNumber) {
    return typedNumber === Number(optionText)
  }
  return optionText.toLowerCase().startsWith(typedText.trim().toLowerCase())
}

// One box of a `TimeField`: a text field the person can type in, with a list of
// choices under it. The list opens when the box gets focus. The up and down arrow
// keys move through the rows, Enter picks the marked row, and clicking a row
// picks it. Typing marks the row that equals the typed number, and Enter or
// leaving the box commits what was typed. Escape closes the list and drops what
// was typed. Focus stays in the text field the whole time, so typing never gets
// interrupted by the list. Clicking the box selects its text, so typing replaces
// the old value. There is no length limit: text that is not a valid value is
// dropped when it is committed, and the box shows the old value again.
export function TimeSegmentField({
  ariaLabel,
  text,
  options,
  widthClassName,
  isDisabled,
  isCompact = false,
  onCommitText,
}: TimeSegmentFieldProps) {
  const listId = useId()
  const optionListRef = useRef<HTMLDivElement>(null)
  const [isListOpen, setIsListOpen] = useState(false)
  // The text being typed, or null while the box shows `text`.
  const [draftText, setDraftText] = useState<string | null>(null)
  // The row marked by the arrow keys, or by typing a number that matches a row.
  const [markedOptionIndex, setMarkedOptionIndex] = useState<number | null>(null)

  const shownText = draftText ?? text

  useEffect(() => {
    if (!isListOpen || markedOptionIndex === null) {
      return
    }
    const optionList = optionListRef.current
    const markedOptionButton = optionList?.querySelectorAll<HTMLButtonElement>('[role="option"]')[markedOptionIndex]
    if (!optionList || !markedOptionButton) {
      return
    }
    // Scrolls only the list, by the least amount that shows the marked row.
    // `scrollIntoView` would also scroll the page, which moves the box away from
    // the pointer while it is being clicked, and the click then lands on the list.
    const markedOptionTop = markedOptionButton.offsetTop
    const markedOptionBottom = markedOptionTop + markedOptionButton.offsetHeight
    const listIsScrolledPastTheRow = markedOptionTop < optionList.scrollTop
    const rowIsBelowTheVisibleList = markedOptionBottom > optionList.scrollTop + optionList.clientHeight
    if (listIsScrolledPastTheRow) {
      optionList.scrollTop = markedOptionTop
    } else if (rowIsBelowTheVisibleList) {
      optionList.scrollTop = markedOptionBottom - optionList.clientHeight
    }
  }, [isListOpen, markedOptionIndex])

  function openList() {
    const pickedOptionIndex = options.findIndex((optionText) => optionText === text)
    setMarkedOptionIndex(pickedOptionIndex >= 0 ? pickedOptionIndex : null)
    setIsListOpen(true)
  }

  function closeListAndDropDraft() {
    setIsListOpen(false)
    setDraftText(null)
    setMarkedOptionIndex(null)
  }

  function commitAndCloseList(committedText: string) {
    setIsListOpen(false)
    setDraftText(null)
    setMarkedOptionIndex(null)
    onCommitText(committedText)
  }

  function typeText(typedText: string) {
    setDraftText(typedText)
    setIsListOpen(true)
    const matchingOptionIndex = options.findIndex((optionText) => sameNumberOrText(typedText, optionText))
    setMarkedOptionIndex(matchingOptionIndex >= 0 ? matchingOptionIndex : null)
  }

  function moveMarkedOption(indexStep: number) {
    if (!isListOpen) {
      openList()
      return
    }
    const lastOptionIndex = options.length - 1
    const startIndex = markedOptionIndex ?? (indexStep > 0 ? -1 : lastOptionIndex + 1)
    const nextIndex = Math.min(Math.max(startIndex + indexStep, 0), lastOptionIndex)
    setMarkedOptionIndex(nextIndex)
  }

  function commitOnEnter() {
    if (draftText !== null) {
      commitAndCloseList(draftText)
      return
    }
    if (isListOpen && markedOptionIndex !== null) {
      commitAndCloseList(options[markedOptionIndex])
      return
    }
    setIsListOpen(false)
  }

  function handleKeyDown(keyEvent: KeyboardEvent<HTMLInputElement>) {
    if (keyEvent.key === "ArrowDown" || keyEvent.key === "ArrowUp") {
      keyEvent.preventDefault()
      moveMarkedOption(keyEvent.key === "ArrowDown" ? 1 : -1)
      return
    }
    if (keyEvent.key === "Enter") {
      keyEvent.preventDefault()
      commitOnEnter()
      return
    }
    const hasSomethingToClose = isListOpen || draftText !== null
    if (keyEvent.key === "Escape" && hasSomethingToClose) {
      // Only the list closes; a panel around this field keeps its own Escape.
      keyEvent.preventDefault()
      keyEvent.stopPropagation()
      closeListAndDropDraft()
    }
  }

  function commitDraftWhenFocusLeaves(focusEvent: FocusEvent<HTMLDivElement>) {
    const focusIsLeavingSegment = !focusEvent.currentTarget.contains(focusEvent.relatedTarget)
    if (!focusIsLeavingSegment) {
      return
    }
    if (draftText !== null) {
      commitAndCloseList(draftText)
      return
    }
    setIsListOpen(false)
    setMarkedOptionIndex(null)
  }

  return (
    <div className={`relative ${widthClassName}`} onBlur={commitDraftWhenFocusLeaves}>
      <input
        type="text"
        role="combobox"
        aria-label={ariaLabel}
        aria-expanded={isListOpen}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={
          isListOpen && markedOptionIndex !== null ? `${listId}-${markedOptionIndex}` : undefined
        }
        autoComplete="off"
        inputMode="numeric"
        disabled={isDisabled}
        placeholder={EMPTY_SEGMENT_PLACEHOLDER}
        value={shownText}
        className={`w-full rounded-shape-xs bg-transparent text-center ${isCompact ? "text-body-md font-semibold" : "text-body-lg"} text-on-surface placeholder:text-outline focus:bg-surface-container-highest focus:outline-none`}
        onChange={(changeEvent) => typeText(changeEvent.target.value)}
        onFocus={openList}
        // Selecting on click and not on focus: the mouse button coming up after
        // the focus puts the caret back and drops a selection made on focus, so
        // typing would add to the old text instead of replacing it.
        onClick={(clickEvent) => {
          clickEvent.currentTarget.select()
          openList()
        }}
        onKeyDown={handleKeyDown}
      />
      {isListOpen ? (
        <div
          ref={optionListRef}
          id={listId}
          role="listbox"
          aria-label={ariaLabel}
          className="absolute top-full left-1/2 layer-menu mt-2 flex max-h-64 w-20 -translate-x-1/2 flex-col overflow-y-auto rounded-shape-md border border-surface-container-high/60 bg-surface-container-high py-2 shadow-floating backdrop-blur-xl"
        >
          {options.map((optionText, optionIndex) => {
            const isPicked = optionText === text
            const isMarked = optionIndex === markedOptionIndex
            return (
              <Button
                key={optionText}
                id={`${listId}-${optionIndex}`}
                type="button"
                role="option"
                tabIndex={-1}
                aria-selected={isPicked}
                // Keeps focus in the text field, so picking a row does not blur it.
                onMouseDown={(mouseEvent) => mouseEvent.preventDefault()}
                onClick={() => commitAndCloseList(optionText)}
                className={`w-full shrink-0 cursor-pointer px-4 py-2 text-center text-body-lg transition-colors outline-none hover:bg-surface-container ${
                  isMarked ? "bg-surface-container" : ""
                } ${isPicked ? "text-primary" : "text-on-surface"}`}
              >
                {optionText}
              </Button>
            )
          })}
        </div>
      ) : null}
    </div>
  )
}
