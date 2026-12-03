import type { ReactNode } from "react"
import { SkeletonTheme } from "react-loading-skeleton"

const skeletonBaseColor = "var(--color-surface-container-high)"
const skeletonHighlightColor = "color-mix(in srgb, var(--color-on-surface) 22%, var(--color-surface-container-high))"
const skeletonBorderRadius = "0.25rem"
const skeletonSweepDurationSeconds = 1.5

export function AppSkeletonTheme({ children }: { children: ReactNode }) {
  return (
    <SkeletonTheme
      baseColor={skeletonBaseColor}
      highlightColor={skeletonHighlightColor}
      borderRadius={skeletonBorderRadius}
      duration={skeletonSweepDurationSeconds}
    >
      {children}
    </SkeletonTheme>
  )
}
