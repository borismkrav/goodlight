// Reads a color from the theme in `index.css` for code that draws on a
// <canvas>. A canvas takes a color as a plain value, not a Tailwind class or a
// `var(--color-...)` reference, so the drawing code asks the page for the
// token's current value. The canvas then stays in step with the theme instead
// of keeping its own copy of each hex value. The value is read once, when the
// drawing starts, so a canvas that is already running keeps its colors until
// it is started again.

export type RgbColor = {
  red: number
  green: number
  blue: number
}

// The red, green and blue parts of the theme token `--color-<colorToken>`.
// Every color token in `index.css` is written as #rrggbb. A missing token or
// another format is a bug in the theme, so it throws instead of drawing in a
// wrong color.
export function readThemeColor(colorToken: string): RgbColor {
  const variableName = `--color-${colorToken}`
  const tokenValue = getComputedStyle(document.documentElement).getPropertyValue(variableName).trim()
  const hexMatch = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(tokenValue)
  if (hexMatch === null) {
    throw new Error(`Theme color ${variableName} is missing or is not a #rrggbb value: "${tokenValue}"`)
  }
  const [, redHex = "00", greenHex = "00", blueHex = "00"] = hexMatch
  return {
    red: Number.parseInt(redHex, 16),
    green: Number.parseInt(greenHex, 16),
    blue: Number.parseInt(blueHex, 16),
  }
}

// The color as a CSS `rgba()` value a canvas accepts. `alpha` runs from 0
// (invisible) to 1 (solid), so one theme color can be drawn at any strength.
export function formatRgba({ color, alpha }: { color: RgbColor; alpha: number }): string {
  return `rgba(${color.red}, ${color.green}, ${color.blue}, ${alpha})`
}
