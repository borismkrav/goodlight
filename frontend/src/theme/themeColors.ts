// The four colors a person can choose on the Appearance settings page, and the
// values that go with them. The app works out every shade it uses (backgrounds,
// text, outlines, accents) from these four, in `buildThemeColorsCss.ts`.

import type { Person } from "../api/types.ts"

// One entry per color the person can pick. A `#rrggbb` string is a chosen
// color. Null means the person did not choose one, so the app keeps the
// built-in color that `index.css` gives that part of the palette.
export type ThemeColors = {
  // The brand color: buttons, links, the selected tab, glows.
  primary: string | null
  // A second accent, used for the smaller highlights.
  secondary: string | null
  // A third accent, used for success and "confirmed" marks.
  tertiary: string | null
  // The color the backgrounds, text and lines are tinted with. A gray gives
  // plain backgrounds; a warm or cool color gives tinted ones.
  neutral: string | null
}

export type ThemeColorRole = keyof ThemeColors

// The four colors in the order the Appearance page shows them.
export const THEME_COLOR_ROLES: ThemeColorRole[] = ["primary", "secondary", "tertiary", "neutral"]

// A person who has chosen nothing. Landing and onboarding apply it so they
// always look the way the app ships, and Reset to default saves it.
export const NO_CUSTOM_THEME_COLORS: ThemeColors = {
  primary: null,
  secondary: null,
  tertiary: null,
  neutral: null,
}

// The color a swatch shows while its role has no chosen color. They are close
// to the built-in colors in `index.css`, so the swatch matches what the screen
// looks like, and the browser's color picker opens on a sensible starting
// point. They are only for display: a role the person has not chosen is
// still null, and the screen still uses the built-in color.
export const BUILT_IN_THEME_SWATCH_COLORS: Record<ThemeColorRole, string> = {
  primary: "#f5a524",
  secondary: "#fbbc44",
  tertiary: "#3bcd8c",
  neutral: "#77767b",
}

// The four chosen colors of a person, in the shape the palette builder reads.
export function readThemeColorsOfPerson(person: Person): ThemeColors {
  return {
    primary: person.theme_primary_color,
    secondary: person.theme_secondary_color,
    tertiary: person.theme_tertiary_color,
    neutral: person.theme_neutral_color,
  }
}

// True when at least one color has been chosen, so Reset to default has
// something to reset.
export function hasChosenThemeColor(themeColors: ThemeColors): boolean {
  return THEME_COLOR_ROLES.some((themeColorRole) => themeColors[themeColorRole] !== null)
}
