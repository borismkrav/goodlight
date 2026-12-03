// Puts the person's chosen colors on the page. The CSS lives in one `<style>`
// element in the document head, so changing colors replaces that one element's
// text and the browser repaints every element that reads a color variable. No
// React component has to redraw, because Tailwind classes such as `bg-surface`
// are written as `var(--color-surface)` and the browser re-reads the variable.

import { buildThemeColorsCss } from "./buildThemeColorsCss.ts"
import type { ThemeColors } from "./themeColors.ts"

// The id of the `<style>` element. The script in `index.html` creates the
// element with this id before the first paint from the cached colors, and
// `applyThemeColors` then finds it and takes it over, so the page never has
// two copies. Change the id in both places together.
const CUSTOM_THEME_COLORS_STYLE_ELEMENT_ID = "custom-theme-colors"

// Replaces the colors on the page with the CSS for `themeColors`. An empty
// choice writes empty CSS, which gives every role back its built-in value.
export function applyThemeColors(themeColors: ThemeColors): void {
  let styleElement = document.getElementById(CUSTOM_THEME_COLORS_STYLE_ELEMENT_ID)
  if (styleElement === null) {
    styleElement = document.createElement("style")
    styleElement.id = CUSTOM_THEME_COLORS_STYLE_ELEMENT_ID
    document.head.appendChild(styleElement)
  }
  styleElement.textContent = buildThemeColorsCss(themeColors)
}
