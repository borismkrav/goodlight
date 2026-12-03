// Turns the colors a person chose into the CSS that repaints the app.
//
// `index.css` holds a built-in palette: a CSS variable such as
// `--color-surface` for every role, with a dark value and a light value. A
// person chooses up to four colors, and this file works out the dark and light
// value of each role that belongs to a chosen color. The result is a CSS text
// that sets those variables with a higher priority than `index.css`, so every
// class that reads them (`bg-surface`, `text-primary`) changes at once, and a
// role whose color was not chosen keeps its built-in value.
//
// The shades come from tonal palettes, the Material Design 3 method. A tonal
// palette keeps the hue and the colorfulness of one color and varies only the
// tone, which is the lightness from 0 (black) to 100 (white). Every role is a
// fixed tone of one palette: text on a surface is always a high tone on a low
// one, whatever hue the person picked, so the text stays readable. Colors that
// carry a meaning (error, the sun chart, the colors over photos) are not made
// here, so they never change.

import {
  argbFromHex,
  Contrast,
  Hct,
  hexFromArgb,
  TonalPalette,
} from "@material/material-color-utilities"
import { hasChosenThemeColor, type ThemeColors } from "./themeColors.ts"

type ThemeName = "dark" | "light"

// The tone each token takes, in the dark theme and in the light theme.
type TokenTones = { token: string; darkTone: number; lightTone: number }

// The roles that belong to the primary color. `primary-container` is not in
// the list because it is the chosen color itself; see
// `buildPrimaryTokenColors`.
const PRIMARY_TOKEN_TONES: TokenTones[] = [
  { token: "primary", darkTone: 80, lightTone: 40 },
  { token: "on-primary", darkTone: 20, lightTone: 100 },
  { token: "primary-fixed", darkTone: 90, lightTone: 90 },
  { token: "primary-fixed-dim", darkTone: 80, lightTone: 80 },
  { token: "surface-tint", darkTone: 80, lightTone: 40 },
]

const SECONDARY_TOKEN_TONES: TokenTones[] = [{ token: "secondary", darkTone: 80, lightTone: 40 }]

const TERTIARY_TOKEN_TONES: TokenTones[] = [{ token: "tertiary", darkTone: 80, lightTone: 40 }]

// The backgrounds and the main text. These use the neutral color at a very low
// colorfulness, so the page is tinted and not painted.
const NEUTRAL_SURFACE_TOKEN_TONES: TokenTones[] = [
  { token: "background", darkTone: 6, lightTone: 98 },
  { token: "surface", darkTone: 6, lightTone: 98 },
  { token: "surface-bright", darkTone: 24, lightTone: 98 },
  { token: "surface-variant", darkTone: 22, lightTone: 90 },
  { token: "surface-container-lowest", darkTone: 4, lightTone: 100 },
  { token: "surface-container-low", darkTone: 10, lightTone: 96 },
  { token: "surface-container", darkTone: 12, lightTone: 94 },
  { token: "surface-container-high", darkTone: 17, lightTone: 92 },
  { token: "surface-container-highest", darkTone: 22, lightTone: 90 },
  { token: "on-surface", darkTone: 90, lightTone: 10 },
]

// The softer text and the lines. They use the neutral color at a slightly
// higher colorfulness, so secondary text and borders carry a little more of
// the tint than the backgrounds do. `outline` is the secondary text color, so its
// tones keep at least 4.5:1 against the highest surface of each theme (tone 90
// in the light theme, tone 24 in the dark one).
const NEUTRAL_VARIANT_TOKEN_TONES: TokenTones[] = [
  { token: "on-surface-variant", darkTone: 80, lightTone: 30 },
  { token: "outline", darkTone: 68, lightTone: 42 },
  { token: "outline-variant", darkTone: 30, lightTone: 80 },
]

// How colorful the neutral palettes may be, in Material's chroma units. A
// person who picks a vivid neutral gets a visible but gentle tint instead of
// a page painted in that color.
const NEUTRAL_SURFACE_MAX_CHROMA = 6
const NEUTRAL_VARIANT_MAX_CHROMA = 12

// The range of tones the accent `primary-container` may take. The app draws
// glows, outlines and filled chips with this color on both dark and light
// backgrounds, so a chosen color that is almost black or almost white would
// vanish on one of them. Outside this range the color keeps its hue and
// colorfulness and moves to the nearest tone inside it.
const PRIMARY_CONTAINER_MIN_TONE = 45
const PRIMARY_CONTAINER_MAX_TONE = 80

// The tone of text drawn on `primary-container`: near black or white,
// whichever is easier to read on the chosen color.
const DARK_TEXT_TONE = 10
const LIGHT_TEXT_TONE = 100

// The color of every token in `tokenTonesList` for one theme, taken from the
// palette. Each entry is `--color-<token>` mapped to a `#rrggbb` value.
function buildTokenColorsFromPalette({
  palette,
  tokenTonesList,
  themeName,
}: {
  palette: TonalPalette
  tokenTonesList: TokenTones[]
  themeName: ThemeName
}): Record<string, string> {
  const tokenColors: Record<string, string> = {}
  for (const tokenTones of tokenTonesList) {
    const tone = themeName === "dark" ? tokenTones.darkTone : tokenTones.lightTone
    tokenColors[tokenTones.token] = hexFromArgb(palette.tone(tone))
  }
  return tokenColors
}

// The primary roles. `primary-container` is the chosen color, moved into the
// tone range above, in both themes, because the app uses it as the brand
// accent and the person expects to see the color they picked. The text on it
// is chosen by contrast with that color.
function buildPrimaryTokenColors({
  primaryColor,
  themeName,
}: {
  primaryColor: string
  themeName: ThemeName
}): Record<string, string> {
  const primaryPalette = TonalPalette.fromInt(argbFromHex(primaryColor))
  const chosenTone = Hct.fromInt(argbFromHex(primaryColor)).tone
  const containerTone = Math.min(Math.max(chosenTone, PRIMARY_CONTAINER_MIN_TONE), PRIMARY_CONTAINER_MAX_TONE)

  const contrastWithDarkText = Contrast.ratioOfTones(containerTone, DARK_TEXT_TONE)
  const contrastWithLightText = Contrast.ratioOfTones(containerTone, LIGHT_TEXT_TONE)
  const textOnContainerTone = contrastWithDarkText >= contrastWithLightText ? DARK_TEXT_TONE : LIGHT_TEXT_TONE

  return {
    ...buildTokenColorsFromPalette({ palette: primaryPalette, tokenTonesList: PRIMARY_TOKEN_TONES, themeName }),
    "primary-container": hexFromArgb(primaryPalette.tone(containerTone)),
    "on-primary-container": hexFromArgb(primaryPalette.tone(textOnContainerTone)),
  }
}

// The neutral roles: two palettes with the chosen color's hue, one for the
// backgrounds and main text, and one for the softer text and the lines.
function buildNeutralTokenColors({
  neutralColor,
  themeName,
}: {
  neutralColor: string
  themeName: ThemeName
}): Record<string, string> {
  const neutralHct = Hct.fromInt(argbFromHex(neutralColor))
  const surfaceChroma = Math.min(neutralHct.chroma, NEUTRAL_SURFACE_MAX_CHROMA)
  const variantChroma = Math.min(neutralHct.chroma, NEUTRAL_VARIANT_MAX_CHROMA)
  const surfacePalette = TonalPalette.fromHueAndChroma(neutralHct.hue, surfaceChroma)
  const variantPalette = TonalPalette.fromHueAndChroma(neutralHct.hue, variantChroma)

  return {
    ...buildTokenColorsFromPalette({
      palette: surfacePalette,
      tokenTonesList: NEUTRAL_SURFACE_TOKEN_TONES,
      themeName,
    }),
    ...buildTokenColorsFromPalette({
      palette: variantPalette,
      tokenTonesList: NEUTRAL_VARIANT_TOKEN_TONES,
      themeName,
    }),
  }
}

// Every token that belongs to a chosen color, for one theme. A color that was
// not chosen adds nothing, so its roles keep the value from `index.css`.
function buildTokenColorsForTheme({
  themeColors,
  themeName,
}: {
  themeColors: ThemeColors
  themeName: ThemeName
}): Record<string, string> {
  let tokenColors: Record<string, string> = {}
  if (themeColors.primary !== null) {
    tokenColors = { ...tokenColors, ...buildPrimaryTokenColors({ primaryColor: themeColors.primary, themeName }) }
  }
  if (themeColors.secondary !== null) {
    const secondaryPalette = TonalPalette.fromInt(argbFromHex(themeColors.secondary))
    tokenColors = {
      ...tokenColors,
      ...buildTokenColorsFromPalette({
        palette: secondaryPalette,
        tokenTonesList: SECONDARY_TOKEN_TONES,
        themeName,
      }),
    }
  }
  if (themeColors.tertiary !== null) {
    const tertiaryPalette = TonalPalette.fromInt(argbFromHex(themeColors.tertiary))
    tokenColors = {
      ...tokenColors,
      ...buildTokenColorsFromPalette({
        palette: tertiaryPalette,
        tokenTonesList: TERTIARY_TOKEN_TONES,
        themeName,
      }),
    }
  }
  if (themeColors.neutral !== null) {
    tokenColors = { ...tokenColors, ...buildNeutralTokenColors({ neutralColor: themeColors.neutral, themeName }) }
  }
  return tokenColors
}

function formatCssRule({
  selector,
  tokenColors,
}: {
  selector: string
  tokenColors: Record<string, string>
}): string {
  const declarationLines = Object.entries(tokenColors).map(
    ([token, color]) => `  --color-${token}: ${color};`,
  )
  return `${selector} {\n${declarationLines.join("\n")}\n}`
}

// The CSS text for the colors a person chose, or an empty string when they
// chose none. The selectors are `html:root` and `html:root[data-theme="light"]`:
// each has one more part than the `:root` rules in `index.css`, so they win
// whatever order the two stylesheets load in. The dark rule applies to both
// themes and the light rule overrides it when `data-theme="light"` is set, the
// same way `index.css` is built, so switching between System, Light and Dark
// needs no new CSS.
export function buildThemeColorsCss(themeColors: ThemeColors): string {
  if (!hasChosenThemeColor(themeColors)) {
    return ""
  }
  const darkTokenColors = buildTokenColorsForTheme({ themeColors, themeName: "dark" })
  const lightTokenColors = buildTokenColorsForTheme({ themeColors, themeName: "light" })
  return [
    formatCssRule({ selector: "html:root", tokenColors: darkTokenColors }),
    formatCssRule({ selector: 'html:root[data-theme="light"]', tokenColors: lightTokenColors }),
  ].join("\n")
}
