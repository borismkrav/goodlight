import type { SimpleIcon } from "simple-icons"
import { sizeClassNameByIconSize, type IconSize } from "./iconSizes.ts"

// The part of a logo that `BrandIcon` draws: an SVG path in a 24-unit square.
export type BrandLogo = Pick<SimpleIcon, "path">

type BrandIconProps = {
  // One logo from the `simple-icons` package, such as `siInstagram`, or a
  // logo kept in this project, such as `linkedInLogo`. Only the SVG path is used.
  brandIcon: BrandLogo
  size: IconSize
  // Color and layout classes only, as for `MaterialIcon`.
  className?: string
}

// A company's logo, such as Instagram's, drawn at one of the theme's five icon
// sizes. Material Symbols has no brand logos, so the contact list draws these
// from the `simple-icons` package instead. The logo is filled with the current
// text color, not the brand's own color, so it follows the theme like every
// other icon. Every logo is drawn in a 24-unit square that it fills edge to
// edge, so it is drawn a little smaller than its box to match the visual size
// of a Material icon next to it.
export function BrandIcon({ brandIcon, size, className }: BrandIconProps) {
  const wrapperClassName = ["inline-flex items-center justify-center leading-none", sizeClassNameByIconSize[size], className]
    .filter(Boolean)
    .join(" ")

  return (
    <span aria-hidden="true" className={wrapperClassName}>
      <svg viewBox="0 0 24 24" className="h-[0.85em] w-[0.85em] fill-current">
        <path d={brandIcon.path} />
      </svg>
    </span>
  )
}
