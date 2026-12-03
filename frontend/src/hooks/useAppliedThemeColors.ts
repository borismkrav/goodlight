import { useLayoutEffect } from "react"
import { applyThemeColors } from "../theme/themeColorStyle.ts"
import type { ThemeColors } from "../theme/themeColors.ts"

// Puts a screen's chosen colors on the page, the same way
// `useAppliedThemePreference` puts on the light or dark theme.
//
// Every screen states its own colors when it appears: `RequirePerson` passes
// the person's colors, the Appearance page passes the colors being edited so
// a pick is visible at once, and the landing and onboarding screens pass
// `NO_CUSTOM_THEME_COLORS` so they look the way the app ships. Colors are
// never cleared when a screen goes away, for the reason given in
// `useAppliedThemePreference`: the page transition keeps the old screen
// mounted after the new one has already set its colors. Null means the person
// is still loading, and the page keeps the colors it has.
//
// It is a layout effect so the colors are set before the screen is painted,
// and a canvas that reads a color when it starts sees the new value. The
// effect depends on the four color values and not on the object, because
// the caller builds a new object on every render and the page should only be
// repainted when a color changes.
export function useAppliedThemeColors(themeColors: ThemeColors | null): void {
  const isStillLoading = themeColors === null
  const primaryColor = themeColors?.primary ?? null
  const secondaryColor = themeColors?.secondary ?? null
  const tertiaryColor = themeColors?.tertiary ?? null
  const neutralColor = themeColors?.neutral ?? null

  useLayoutEffect(() => {
    if (isStillLoading) {
      return
    }
    applyThemeColors({
      primary: primaryColor,
      secondary: secondaryColor,
      tertiary: tertiaryColor,
      neutral: neutralColor,
    })
  }, [isStillLoading, primaryColor, secondaryColor, tertiaryColor, neutralColor])
}
