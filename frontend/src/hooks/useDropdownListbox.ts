import { useEffect, useRef, useState, type FocusEvent, type KeyboardEvent } from "react"
import { useCloseOnOutsidePointerDown } from "./useCloseOnOutsidePointerDown.ts"

// The open-and-close and keyboard behavior that `DropdownSelect` and
// `MultiSelectDropdown` share, so the two lists open, close, and move focus the
// same way. The caller attaches the three refs to its root, its trigger button,
// and its list, and spreads the returned handlers onto the root and the list.
//
// Opening the list moves focus to the first picked row, or to the first row when
// nothing is picked. The arrow keys move between rows, Home and End jump to the
// ends, and Escape closes the list and puts focus back on the trigger. A click
// outside the dropdown, or Tab out of it, also closes it. Enter and Space need no
// code: each row is a button, so the browser clicks it.
export function useDropdownListbox() {
  const [isListOpen, setIsListOpen] = useState(false)
  const dropdownRootRef = useRef<HTMLDivElement>(null)
  const triggerButtonRef = useRef<HTMLButtonElement>(null)
  const choiceListRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!isListOpen) {
      return
    }
    const firstSelectedOptionButton = choiceListRef.current?.querySelector<HTMLButtonElement>('[aria-selected="true"]')
    const firstOptionButton = choiceListRef.current?.querySelector<HTMLButtonElement>('[role="option"]')
    const optionButtonToFocus = firstSelectedOptionButton ?? firstOptionButton
    optionButtonToFocus?.focus()
    optionButtonToFocus?.scrollIntoView({ block: "nearest" })
  }, [isListOpen])

  useCloseOnOutsidePointerDown({
    isActive: isListOpen,
    containerRefs: [dropdownRootRef],
    onPointerDownOutside: () => setIsListOpen(false),
  })

  function closeListAndFocusTrigger() {
    setIsListOpen(false)
    triggerButtonRef.current?.focus()
  }

  function closeListWhenFocusLeavesDropdown(focusEvent: FocusEvent<HTMLDivElement>) {
    const focusIsLeavingDropdown = !focusEvent.currentTarget.contains(focusEvent.relatedTarget)
    if (focusIsLeavingDropdown) {
      setIsListOpen(false)
    }
  }

  function moveFocusInChoiceList(keyEvent: KeyboardEvent<HTMLDivElement>) {
    if (keyEvent.key === "Escape") {
      keyEvent.preventDefault()
      closeListAndFocusTrigger()
      return
    }
    const optionButtons = Array.from(choiceListRef.current?.querySelectorAll<HTMLButtonElement>('[role="option"]') ?? [])
    const focusedOptionIndex = optionButtons.findIndex((optionButton) => optionButton === document.activeElement)
    const lastOptionIndex = optionButtons.length - 1
    const nextOptionIndexByKey: Record<string, number> = {
      ArrowDown: Math.min(focusedOptionIndex + 1, lastOptionIndex),
      ArrowUp: Math.max(focusedOptionIndex - 1, 0),
      Home: 0,
      End: lastOptionIndex,
    }
    const nextOptionIndex = nextOptionIndexByKey[keyEvent.key]
    if (nextOptionIndex === undefined) {
      return
    }
    keyEvent.preventDefault()
    optionButtons[nextOptionIndex]?.focus()
  }

  return {
    isListOpen,
    setIsListOpen,
    dropdownRootRef,
    triggerButtonRef,
    choiceListRef,
    closeListAndFocusTrigger,
    closeListWhenFocusLeavesDropdown,
    moveFocusInChoiceList,
  }
}
