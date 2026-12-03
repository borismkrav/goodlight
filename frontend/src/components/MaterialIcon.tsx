import { sizeClassNameByIconSize, type IconSize } from "./iconSizes.ts"

type MaterialIconProps = {
  name: string
  size: IconSize
  // Color and layout classes only. The size comes from `size`, so an icon
  // cannot pick a pixel size outside the theme's five.
  className?: string
}

export function MaterialIcon({ name, size, className }: MaterialIconProps) {
  const wrapperClassName = ["inline-flex items-center leading-none", sizeClassNameByIconSize[size], className]
    .filter(Boolean)
    .join(" ")

  return (
    <span aria-hidden="true" className={wrapperClassName}>
      <span className="material-symbols-outlined">{name}</span>
    </span>
  )
}
