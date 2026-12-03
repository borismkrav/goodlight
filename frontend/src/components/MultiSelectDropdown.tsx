import { useId } from "react"
import { useDropdownListbox } from "../hooks/useDropdownListbox.ts"
import { Button } from "./Button.tsx"
import type { DropdownSelectChoice } from "./DropdownSelect.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { TruncatedText } from "./TruncatedText.tsx"

type MultiSelectDropdownProps<Value extends string> = {
  // The id of the visible label that names this control, such as "Kit items".
  labelId: string
  choices: DropdownSelectChoice<Value>[]
  // The values that are ticked, in the order the person ticked them.
  selectedValues: Value[]
  // Called with the whole new list each time a row is ticked or unticked.
  onChange: (selectedValues: Value[]) => void
  // What the button says while nothing is ticked, such as "No kit items".
  emptySelectionLabel: string
  isDisabled?: boolean
  // The width of the button; the open list has the same width.
  widthClassName: string
}

// A button that opens a list of choices where any number can be ticked, used
// where one thing needs several of a list, such as a shot that needs a lens and
// a reflector. The button lists the ticked choices, separated by commas, and the
// full text shows on hover when it is cut off. Unlike `DropdownSelect`, picking a
// row ticks or unticks it and leaves the list open, so several rows can be
// ticked in one visit; Escape, a click outside, or Tab out of it closes the list.
//
// A ticked value that is no longer in `choices` (the item was removed while the
// form was open) is not shown, and `onChange` drops it the next time a row is
// toggled.
export function MultiSelectDropdown<Value extends string>({
  labelId,
  choices,
  selectedValues,
  onChange,
  emptySelectionLabel,
  isDisabled = false,
  widthClassName,
}: MultiSelectDropdownProps<Value>) {
  const valueId = useId()
  const {
    isListOpen,
    setIsListOpen,
    dropdownRootRef,
    triggerButtonRef,
    choiceListRef,
    closeListWhenFocusLeavesDropdown,
    moveFocusInChoiceList,
  } = useDropdownListbox()

  const availableSelectedValues = selectedValues.filter((selectedValue) =>
    choices.some((choice) => choice.value === selectedValue),
  )
  const selectedLabels = availableSelectedValues.map((selectedValue) => {
    const selectedChoice = choices.find((choice) => choice.value === selectedValue)
    return selectedChoice?.label ?? ""
  })
  const triggerLabel = selectedLabels.length === 0 ? emptySelectionLabel : selectedLabels.join(", ")

  function toggleChoice(toggledValue: Value) {
    const wasSelected = availableSelectedValues.includes(toggledValue)
    if (wasSelected) {
      onChange(availableSelectedValues.filter((selectedValue) => selectedValue !== toggledValue))
      return
    }
    onChange([...availableSelectedValues, toggledValue])
  }

  return (
    <div ref={dropdownRootRef} className={`relative ${widthClassName}`} onBlur={closeListWhenFocusLeavesDropdown}>
      <Button
        ref={triggerButtonRef}
        type="button"
        aria-haspopup="listbox"
        aria-expanded={isListOpen}
        aria-labelledby={`${labelId} ${valueId}`}
        disabled={isDisabled}
        onClick={() => setIsListOpen(!isListOpen)}
        className={`flex h-control-md w-full cursor-pointer items-center justify-between gap-2 rounded-shape-sm border bg-surface-container-low px-3 shadow-raised transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${
          isListOpen
            ? "border-primary/40 text-primary"
            : "border-surface-container-high/60 text-on-surface enabled:hover:border-primary/40"
        }`}
      >
        <TruncatedText
          id={valueId}
          text={triggerLabel}
          className={`min-w-0 text-label-lg ${selectedLabels.length === 0 ? "text-on-surface-variant" : ""}`}
        />
        <MaterialIcon
          size="sm"
          name="expand_more"
          className={`text-outline transition-transform duration-medium ${isListOpen ? "rotate-180" : ""}`}
        />
      </Button>
      {isListOpen ? (
        <div
          ref={choiceListRef}
          role="listbox"
          aria-multiselectable="true"
          aria-labelledby={labelId}
          onKeyDown={moveFocusInChoiceList}
          className="absolute top-full left-0 layer-menu mt-2 flex max-h-80 w-full flex-col overflow-y-auto rounded-shape-md border border-surface-container-high/60 bg-surface-container-high py-2 shadow-floating backdrop-blur-xl"
        >
          {choices.map((choice) => {
            const isSelected = availableSelectedValues.includes(choice.value)
            return (
              <Button
                key={choice.value}
                type="button"
                role="option"
                aria-selected={isSelected}
                onClick={() => toggleChoice(choice.value)}
                className={`flex w-full shrink-0 cursor-pointer items-center gap-3 px-4 py-2 text-left text-body-lg transition-colors outline-none hover:bg-surface-container focus-visible:bg-surface-container ${choice.labelClassName ?? ""} ${
                  isSelected ? "text-primary" : "text-on-surface"
                }`}
              >
                <MaterialIcon size="sm" name={isSelected ? "check_box" : "check_box_outline_blank"} />
                <span className="flex min-w-0 items-center gap-3">
                  {choice.leadingIcon}
                  <TruncatedText text={choice.label} />
                </span>
              </Button>
            )
          })}
        </div>
      ) : null}
    </div>
  )
}
