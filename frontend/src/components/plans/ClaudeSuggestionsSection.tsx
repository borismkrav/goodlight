import { useState, type ReactNode } from "react"
import { Button } from "../Button.tsx"
import { Collapsible } from "../Collapsible.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"

type ClaudeSuggestionsSectionProps = {
  // How many suggestions wait, shown in the heading.
  suggestionCount: number
  // The suggestion cards or rows.
  children: ReactNode
}

// The "Suggested by Claude" group at the top of the Shots, Kit and Timeline
// tabs: the items Claude proposed that the person has not accepted or
// dismissed yet. The heading is a button that hides and shows the group, so a
// long list of suggestions does not push the person's own list off the screen:
// on a plan with 61 shots, 8 suggestion cards sat above shot 1. The heading
// stays when the group is hidden, so the count is still in view. The three tabs
// share this one component, so the group looks and behaves the same on each.
export function ClaudeSuggestionsSection({ suggestionCount, children }: ClaudeSuggestionsSectionProps) {
  const [isOpen, setIsOpen] = useState(true)
  return (
    <section className="flex flex-col gap-3" aria-label="Suggested by Claude">
      <Button
        type="button"
        aria-expanded={isOpen}
        onClick={() => setIsOpen(!isOpen)}
        className="flex w-fit cursor-pointer items-center gap-2 text-label-md font-medium uppercase tracking-wider text-primary transition-colors hover:text-on-surface"
      >
        <span>Suggested by Claude · {suggestionCount}</span>
        <MaterialIcon size="sm" name={isOpen ? "expand_less" : "expand_more"} />
        <span className="text-label-md normal-case tracking-normal text-outline">{isOpen ? "Hide" : "Show"}</span>
      </Button>
      <Collapsible isOpen={isOpen}>{children}</Collapsible>
    </section>
  )
}
