// The five icon sizes in the theme, smallest to largest. `index.css` defines
// each one as a `text-icon-<size>` class.
export type IconSize = "xs" | "sm" | "md" | "lg" | "xl"

// Written out in full so Tailwind finds each class name in the source.
// `MaterialIcon` and `BrandIcon` both read this map, so a brand logo and a
// Material icon of one size line up.
export const sizeClassNameByIconSize: Record<IconSize, string> = {
  xs: "text-icon-xs",
  sm: "text-icon-sm",
  md: "text-icon-md",
  lg: "text-icon-lg",
  xl: "text-icon-xl",
}
