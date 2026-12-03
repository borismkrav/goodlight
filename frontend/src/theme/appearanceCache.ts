// Remembers how the app looked for a person the last time it loaded, so the
// next load can paint that look before the person arrives from the API.
//
// The person's theme, font and colors come from `GET /api/people/{id}`, which
// finishes after the first paint. Without a cache, a person who chose a light
// theme, a serif font and a blue palette would see the built-in dark look for a
// moment and then watch it change. The cache is written whenever
// `RequirePerson` has a person, and it is read in two places: the script in
// `index.html`, before the page first paints, and `RequirePerson`, while it
// loads the person after an in-app navigation, such as picking a profile on the
// landing page.

import type { FontPreference, Person, ThemePreference } from "../api/types.ts"
import { buildThemeColorsCss } from "./buildThemeColorsCss.ts"
import { readThemeColorsOfPerson, THEME_COLOR_ROLES, type ThemeColors } from "./themeColors.ts"

// The storage key is this prefix plus the person id, so two profiles on one
// browser each keep their own look. The script in `index.html` builds the same
// key and reads the same fields; change them in both places together.
const APPEARANCE_CACHE_KEY_PREFIX = "appearance:"

export type CachedAppearance = {
  themePreference: ThemePreference
  fontPreference: FontPreference
  themeColors: ThemeColors
  // The CSS `buildThemeColorsCss` made from `themeColors`, kept so the script
  // in `index.html` can paint it without loading the palette code.
  themeColorsCss: string
}

function isCachedAppearance(value: unknown): value is CachedAppearance {
  if (typeof value !== "object" || value === null) {
    return false
  }
  const candidate = value as Partial<CachedAppearance>
  if (typeof candidate.themePreference !== "string" || typeof candidate.fontPreference !== "string") {
    return false
  }
  if (typeof candidate.themeColorsCss !== "string") {
    return false
  }
  const candidateColors = candidate.themeColors
  if (typeof candidateColors !== "object" || candidateColors === null) {
    return false
  }
  return THEME_COLOR_ROLES.every((themeColorRole) => {
    const color = candidateColors[themeColorRole]
    return color === null || typeof color === "string"
  })
}

// The saved look of a person, or null when nothing is saved or the saved text
// cannot be read. A browser can refuse storage access or hold text from an
// older version of the app, and neither should stop the app from loading.
export function readAppearanceCache(personId: string | null): CachedAppearance | null {
  if (personId === null) {
    return null
  }
  try {
    const cachedText = window.localStorage.getItem(`${APPEARANCE_CACHE_KEY_PREFIX}${personId}`)
    if (cachedText === null) {
      return null
    }
    const cachedValue: unknown = JSON.parse(cachedText)
    return isCachedAppearance(cachedValue) ? cachedValue : null
  } catch {
    return null
  }
}

// Saves how the app looks for this person. A failed write (storage full or
// blocked) is ignored, because the cache only makes the next load smoother.
export function writeAppearanceCache(person: Person): void {
  const themeColors = readThemeColorsOfPerson(person)
  const cachedAppearance: CachedAppearance = {
    themePreference: person.theme_preference,
    fontPreference: person.font_preference,
    themeColors,
    themeColorsCss: buildThemeColorsCss(themeColors),
  }
  try {
    window.localStorage.setItem(
      `${APPEARANCE_CACHE_KEY_PREFIX}${person.person_id}`,
      JSON.stringify(cachedAppearance),
    )
  } catch {
    // Ignored on purpose; see the comment above.
  }
}
