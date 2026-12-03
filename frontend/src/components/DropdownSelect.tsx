import { useId, type ReactNode } from "react"
import { useDropdownListbox } from "../hooks/useDropdownListbox.ts"
import { Button } from "./Button.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { TruncatedText } from "./TruncatedText.tsx"

export type DropdownSelectChoice<Value extends string> = {
  value: Value
  label: string
  // Extra classes for the label text, such as the font a font name is drawn in.
  labelClassName?: string
  // Drawn before the label, in the button and in the list row.
  leadingIcon?: ReactNode
}

type DropdownSelectProps<Value extends string> = {
  // The id of the visible label that names this control, such as "Font".
  labelId: string
  choices: DropdownSelectChoice<Value>[]
  selectedValue: Value
  onSelect: (value: Value) => void
  isDisabled?: boolean
  // The width of the button; the open list has the same width.
  widthClassName: string
  // Shown in the button, dimmed, while `selectedValue` matches none of the
  // choices. Without it the button shows the first choice in that case.
  placeholderLabel?: string
}

// A button that opens a list of choices below it, used where a native
// `<select>` cannot draw what each choice needs: the font picker draws each
// font's name in that font, and the contact type picker draws each type's
// logo. The button shows the picked choice, or the placeholder when nothing is
// picked yet; picking a row calls `onSelect` and closes the list.
//
// The list is a listbox that `useDropdownListbox` opens, closes, and moves focus
// in, the same way `MultiSelectDropdown` does.
export function DropdownSelect<Value extends string>({
  labelId,
  choices,
  selectedValue,
  onSelect,
  isDisabled = false,
  widthClassName,
  placeholderLabel,
}: DropdownSelectProps<Value>) {
  const valueId = useId()
  const {
    isListOpen,
    setIsListOpen,
    dropdownRootRef,
    triggerButtonRef,
    choiceListRef,
    closeListAndFocusTrigger,
    closeListWhenFocusLeavesDropdown,
    moveFocusInChoiceList,
  } = useDropdownListbox()

  const pickedChoice = choices.find((choice) => choice.value === selectedValue)
  const isShowingPlaceholder = pickedChoice === undefined && placeholderLabel !== undefined
  const selectedChoice = pickedChoice ?? choices[0]
  const buttonLabel = isShowingPlaceholder ? placeholderLabel : selectedChoice.label

  function pickChoice(value: Value) {
    closeListAndFocusTrigger()
    onSelect(value)
  }

  return (
    <div
      ref={dropdownRootRef}
      className={`relative ${widthClassName}`}
      onBlur={closeListWhenFocusLeavesDropdown}
    >
      <Button
        ref={triggerButtonRef}
        type="button"
        aria-haspopup="listbox"
        aria-expanded={isListOpen}
        aria-labelledby={`${labelId} ${valueId}`}
        disabled={isDisabled}
        onClick={() => setIsListOpen(!isListOpen)}
        className={`flex h-control-md w-full cursor-pointer items-center justify-between gap-2 rounded-shape-sm border bg-surface-container-low px-3 shadow-raised transition-colors disabled:cursor-wait ${
          isListOpen
            ? "border-primary/40 text-primary"
            : "border-surface-container-high/60 text-on-surface enabled:hover:border-primary/40"
        }`}
      >
        <span className="flex min-w-0 items-center gap-2">
          {isShowingPlaceholder ? null : selectedChoice.leadingIcon}
          <TruncatedText
            id={valueId}
            text={buttonLabel}
            className={`text-label-lg ${isShowingPlaceholder ? "text-outline" : (selectedChoice.labelClassName ?? "")}`}
          />
        </span>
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
          aria-labelledby={labelId}
          onKeyDown={moveFocusInChoiceList}
          className="absolute top-full left-0 layer-menu mt-2 flex max-h-80 w-full flex-col overflow-y-auto rounded-shape-md border border-surface-container-high/60 bg-surface-container-high py-2 shadow-floating backdrop-blur-xl"
        >
          {choices.map((choice) => {
            const isSelected = selectedValue === choice.value
            return (
              <Button
                key={choice.value}
                type="button"
                role="option"
                aria-selected={isSelected}
                onClick={() => pickChoice(choice.value)}
                className={`flex w-full shrink-0 cursor-pointer items-center justify-between gap-2 px-4 py-2 text-left text-body-lg transition-colors outline-none hover:bg-surface-container focus-visible:bg-surface-container ${choice.labelClassName ?? ""} ${
                  isSelected ? "text-primary" : "text-on-surface"
                }`}
              >
                <span className="flex min-w-0 items-center gap-3">
                  {choice.leadingIcon}
                  <TruncatedText text={choice.label} />
                </span>
                {isSelected ? <MaterialIcon size="sm" name="check" /> : null}
              </Button>
            )
          })}
        </div>
      ) : null}
    </div>
  )
}
