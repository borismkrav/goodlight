import { useLayoutEffect } from "react"
import type { ThemePreference } from "../api/types.ts"

// The media query the browser answers from the operating system's light or
// dark setting.
const SYSTEM_PREFERS_LIGHT_QUERY = "(prefers-color-scheme: light)"

// Puts a screen's color theme on the page by setting `data-theme` on the
// <html> element, which switches the theme tokens in `index.css`. For
// `system` it asks the operating system, and it listens for a change there,
// so the app follows the computer when it switches to dark mode at sunset.
//
// Every screen states its own theme when it appears: `RequirePerson` passes
// the person's choice, and the landing and onboarding screens pass `dark`.
// The theme is never cleared when a screen goes away, because the page
// transition keeps the old screen mounted while it fades out, after the new
// screen has already set its theme; clearing it then would undo the new
// screen's theme. Null means the person is still loading, and the page keeps
// the theme it has.
//
// It is a layout effect so the theme is set before the screen is painted and
// before any ordinary effect runs, such as a canvas that reads theme colors
// when it starts.
export function useAppliedThemePreference(themePreference: ThemePreference | null): void {
  useLayoutEffect(() => {
    if (themePreference === null) {
      return
    }
    const systemPrefersLight = window.matchMedia(SYSTEM_PREFERS_LIGHT_QUERY)

    function applyTheme() {
      let appliedTheme: "light" | "dark" = themePreference === "light" ? "light" : "dark"
      if (themePreference === "system") {
        appliedTheme = systemPrefersLight.matches ? "light" : "dark"
      }
      document.documentElement.dataset.theme = appliedTheme
    }

    applyTheme()
    if (themePreference !== "system") {
      return
    }
    systemPrefersLight.addEventListener("change", applyTheme)
    return () => {
      systemPrefersLight.removeEventListener("change", applyTheme)
    }
  }, [themePreference])
}
