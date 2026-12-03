// A small rounded chip that holds a count, shown next to a section title such as
// a plan year or a gear category, or inside the Gear page's Show archived button.
// One component keeps those counts the same size and color. `isHighlighted` tints
// the chip with the primary color for a count that depends on the user's selection,
// such as the lenses that fit the selected camera body. `isCompact` drops the
// vertical padding, for a count inside a tight row such as a block on the Shoot
// Day chart.
export function CountChip({
  label,
  isHighlighted = false,
  isCompact = false,
}: {
  label: string | number
  isHighlighted?: boolean
  isCompact?: boolean
}) {
  const colorClassName = isHighlighted ? "bg-primary/15 text-primary" : "bg-surface-container-high text-outline"
  const sizeClassName = isCompact ? "px-2" : "px-2 py-1 leading-none"
  return (
    <span
      className={`inline-flex items-center rounded-full text-label-md font-normal normal-case tracking-normal ${sizeClassName} ${colorClassName}`}
    >
      {label}
    </span>
  )
}
