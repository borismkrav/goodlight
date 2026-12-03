import { CountChip } from "../CountChip.tsx"
import type { IconSize } from "../iconSizes.ts"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { Button } from "../Button.tsx"

// Where the header sits: a row inside the list's table, a title above a grid of
// cards, or a small label in the left nav.
export type PlanYearHeaderVariant = "listRow" | "cardSection" | "sidebar"

const headerClassNamesByVariant: Record<PlanYearHeaderVariant, { buttonClassName: string; iconClassName: string; iconSize: IconSize }> = {
  listRow: {
    buttonClassName:
      "gap-2 border-t border-surface-container-high bg-surface-container-lowest/40 px-6 py-2 text-label-lg text-on-surface hover:bg-surface-container-low",
    iconClassName: "text-outline",
    iconSize: "md",
  },
  cardSection: {
    buttonClassName: "gap-2 py-1 text-label-lg text-on-surface hover:text-primary",
    iconClassName: "text-outline",
    iconSize: "md",
  },
  sidebar: {
    buttonClassName:
      "gap-1 py-2 pr-2 pl-2 eyebrow-label hover:text-on-surface-variant",
    iconClassName: "",
    iconSize: "xs",
  },
}

type PlanYearHeaderProps = {
  variant: PlanYearHeaderVariant
  yearLabel: string
  planCount: number
  isCollapsed: boolean
  onToggleCollapsed: () => void
}

// The clickable title of one year section: a chevron, the year, and a chip with
// how many plans the year holds. Clicking it collapses or opens the year. The
// count stays visible while the year is collapsed, so the user can see what is
// hidden. The button has no `aria-label`: its name is its visible text ("2026 5
// plans"), so a voice-control user who says "click 2026" reaches it, and
// `aria-expanded` tells a screen reader whether the year is open.
export function PlanYearHeader({ variant, yearLabel, planCount, isCollapsed, onToggleCollapsed }: PlanYearHeaderProps) {
  const headerClassNames = headerClassNamesByVariant[variant]
  return (
    <Button
      type="button"
      aria-expanded={!isCollapsed}
      className={`flex w-full cursor-pointer items-center text-left transition-colors ${headerClassNames.buttonClassName}`}
      onClick={onToggleCollapsed}
    >
      <MaterialIcon
        name={isCollapsed ? "chevron_right" : "expand_more"}
        size={headerClassNames.iconSize}
        className={headerClassNames.iconClassName}
      />
      <span>{yearLabel}</span>
      <CountChip label={planCount} />
      <span className="sr-only">{planCount === 1 ? "plan" : "plans"}</span>
    </Button>
  )
}
