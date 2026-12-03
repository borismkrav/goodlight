import { useLayoutEffect } from "react"
import type { FontPreference } from "../api/types.ts"

// Puts a screen's font on the page by setting `data-font` on the <html>
// element, which points `--font-sans` at that font in `index.css`, so every
// piece of page text is redrawn in it.
//
// Every screen states its own font when it appears: `RequirePerson` passes
// the person's choice, and the landing and onboarding screens pass `nunito`,
// the app's default font.
// The font is never cleared when a screen goes away, for the same reason as
// the theme in `useAppliedThemePreference`: the page transition keeps the old
// screen mounted while it fades out, after the new screen has already set
// its font. Null means the person is still loading, and the page keeps the
// font it has.
//
// It is a layout effect so the font is set before the screen is painted,
// and the person never sees one frame in the old font.
export function useAppliedFontPreference(fontPreference: FontPreference | null): void {
  useLayoutEffect(() => {
    if (fontPreference === null) {
      return
    }
    document.documentElement.dataset.font = fontPreference
  }, [fontPreference])
}
