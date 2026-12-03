import { useId, useState } from "react"
import type { ReactNode } from "react"
import { MarkdownText } from "./MarkdownText.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { Button } from "./Button.tsx"

// A session message that can offer the user a few options to pick from. It does
// not know what the options are about, so a schedule time, a location, or
// anything else can use it. Each option is a card with three parts:
//
// - a chip with the option's name, top left
// - a round check mark that fills in when the card is picked, top right
// - the option's content, which is any React content, and an Apply button
//
// A message with no options shows only its text. A card whose question is
// already its own message leaves the text out.

export type ChoiceOption = {
  // Stable id handed back to `onApply`.
  optionId: string
  // The short name shown in the chip, such as "Earlier".
  chipLabel: string
  // The body of the card. Pass plain text or JSX. Do not pass an HTML string.
  content: ReactNode
}

type ChoiceMessageProps = {
  // The sentence the agent wrote, or omit it to show only the cards.
  messageText?: string
  // Omit it, or pass an empty list, for a message with nothing to choose.
  options?: ChoiceOption[]
  // Small heading above the cards, such as "Proposed shoot windows".
  optionsTitle?: string
  // Small hint beside the heading, such as "Select an option to confirm".
  optionsHint?: string
  // True while another request runs. It disables every Apply button.
  isApplyDisabled?: boolean
  // The option whose Apply request is running, or null. Its button says "Applying…".
  applyingOptionId?: string | null
  // The option that was already applied, or null. It shows as picked after a
  // reload, when the screen's own memory of the click is gone.
  appliedOptionId?: string | null
  onApply: (optionId: string) => void
}

export function ChoiceMessage({
  messageText,
  options = [],
  optionsTitle,
  optionsHint,
  isApplyDisabled = false,
  applyingOptionId = null,
  appliedOptionId = null,
  onApply,
}: ChoiceMessageProps) {
  return (
    <div className="flex flex-col gap-4">
      {messageText ? <MarkdownText text={messageText} /> : null}
      {options.length > 0 ? (
        <ChoiceCardGroup
          options={options}
          optionsTitle={optionsTitle}
          optionsHint={optionsHint}
          isApplyDisabled={isApplyDisabled}
          applyingOptionId={applyingOptionId}
          appliedOptionId={appliedOptionId}
          onApply={onApply}
        />
      ) : null}
    </div>
  )
}

type ChoiceCardGroupProps = {
  options: ChoiceOption[]
  optionsTitle?: string
  optionsHint?: string
  isApplyDisabled: boolean
  applyingOptionId: string | null
  appliedOptionId: string | null
  onApply: (optionId: string) => void
}

function ChoiceCardGroup({
  options,
  optionsTitle,
  optionsHint,
  isApplyDisabled,
  applyingOptionId,
  appliedOptionId,
  onApply,
}: ChoiceCardGroupProps) {
  // Radio buttons in one group share a name. The id keeps it unique when two
  // messages with options are on screen at once.
  const radioGroupName = useId()
  const [clickedOptionId, setClickedOptionId] = useState<string | null>(null)
  const pickedOptionId = appliedOptionId ?? clickedOptionId

  return (
    <fieldset className="@container flex flex-col gap-3">
      {optionsTitle || optionsHint ? (
        <legend className="mb-3 flex w-full items-center justify-between gap-2 eyebrow-label">
          <span className="font-semibold">{optionsTitle}</span>
          <span className="font-normal normal-case">{optionsHint}</span>
        </legend>
      ) : (
        <legend className="sr-only">Choose an option</legend>
      )}
      <div className="grid grid-cols-1 gap-3 @lg:grid-cols-2">
        {options.map((option) => (
          <ChoiceCard
            key={option.optionId}
            option={option}
            radioGroupName={radioGroupName}
            isPicked={pickedOptionId === option.optionId}
            isApplyDisabled={isApplyDisabled}
            isApplying={applyingOptionId === option.optionId}
            onPick={() => setClickedOptionId(option.optionId)}
            onApply={() => onApply(option.optionId)}
          />
        ))}
      </div>
    </fieldset>
  )
}

type ChoiceCardProps = {
  option: ChoiceOption
  radioGroupName: string
  isPicked: boolean
  isApplyDisabled: boolean
  isApplying: boolean
  onPick: () => void
  onApply: () => void
}

function ChoiceCard({
  option,
  radioGroupName,
  isPicked,
  isApplyDisabled,
  isApplying,
  onPick,
  onApply,
}: ChoiceCardProps) {
  const radioId = `${radioGroupName}-${option.optionId}`
  const cardBorderClassName = isPicked
    ? "border-primary-container bg-primary-container/10"
    : "border-surface-container-high bg-surface-container hover:border-primary-container/40"
  const checkClassName = isPicked
    ? "border-primary-container bg-primary-container text-on-primary-container"
    : "border-outline-variant text-transparent"

  return (
    <div className="relative">
      <input
        id={radioId}
        type="radio"
        name={radioGroupName}
        checked={isPicked}
        onChange={onPick}
        className="peer sr-only"
      />
      <label
        htmlFor={radioId}
        className={`flex h-full cursor-pointer flex-col gap-3 rounded-shape-md border p-4 transition-all duration-short peer-focus-visible:ring-2 peer-focus-visible:ring-primary-container ${cardBorderClassName}`}
      >
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-2 rounded-full border border-primary-container/30 bg-primary-container/15 px-3 py-1 text-label-md font-semibold text-primary">
            <span className="h-1.5 w-1.5 rounded-full bg-primary" />
            {option.chipLabel}
          </span>
          <span
            aria-hidden="true"
            className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full border transition-colors ${checkClassName}`}
          >
            <MaterialIcon size="xs" name="check" />
          </span>
        </div>
        <div className="flex-1 text-body-lg font-semibold text-on-surface">{option.content}</div>
        <div className="flex justify-end border-t border-surface-container-high/70 pt-3">
          <Button
            type="button"
            disabled={isApplyDisabled}
            onClick={() => {
              onPick()
              onApply()
            }}
            className="inline-flex cursor-pointer items-center gap-1 rounded-shape-sm bg-primary-container px-4 h-control-md text-label-lg font-semibold text-on-primary-container shadow-raised transition-all hover:bg-primary-fixed-dim active:scale-95 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <span>{isApplying ? "Applying…" : "Apply"}</span>
            <MaterialIcon size="sm" name="chevron_right" />
          </Button>
        </div>
      </label>
    </div>
  )
}
