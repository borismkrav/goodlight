import { Button } from "../../components/Button.tsx"
import { MaterialIcon } from "../../components/MaterialIcon.tsx"

type SettingsChoiceCardProps = {
  iconName: string
  label: string
  description: string
  isSelected: boolean
  isDisabled?: boolean
  onSelect: () => void
}

// One option in a row of cards where the person picks exactly one, such as
// the experience level or the color theme on the settings pages. The
// parent gives the row `role="radiogroup"`, and each card is a radio button,
// so a screen reader announces the choice. The picked card is lifted and
// glows amber, and a filled dot marks it.
export function SettingsChoiceCard({
  iconName,
  label,
  description,
  isSelected,
  isDisabled = false,
  onSelect,
}: SettingsChoiceCardProps) {
  return (
    <Button
      type="button"
      role="radio"
      aria-checked={isSelected}
      disabled={isDisabled}
      onClick={onSelect}
      className={`flex cursor-pointer flex-col gap-3 rounded-shape-md p-4 text-left transition-all duration-medium disabled:cursor-wait ${
        isSelected
          ? "bg-surface-container-high ring-2 ring-primary-container/25 shadow-glow-md"
          : "bg-surface-container hover:bg-surface-container-high"
      }`}
    >
      <span className="flex items-center justify-between">
        <span className="flex items-center gap-2">
          <MaterialIcon
            size="md"
            name={iconName}
            className={isSelected ? "text-primary-container" : "text-outline"}
          />
          <span className={`text-title-md text-on-surface ${isSelected ? "font-semibold" : ""}`}>{label}</span>
        </span>
        <span
          className={`flex h-4 w-4 items-center justify-center rounded-full ${isSelected ? "bg-primary-container" : "bg-surface-container-highest"}`}
        >
          <span className={`h-2 w-2 rounded-full ${isSelected ? "bg-on-primary-container" : "bg-transparent"}`} />
        </span>
      </span>
      <span className={`text-body-md ${isSelected ? "text-on-surface" : "text-on-surface-variant"}`}>
        {description}
      </span>
    </Button>
  )
}
