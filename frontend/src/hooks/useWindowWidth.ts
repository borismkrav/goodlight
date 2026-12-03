import { useSyncExternalStore } from "react"

// The width classes of the browser window, from narrowest to widest. They are
// the same classes as the `window-medium:`, `window-expanded:` and so on
// variants in `index.css`: compact is a phone, medium is a tablet held upright,
// and expanded and wider are a landscape tablet, a laptop and a desktop.
export type WindowWidthClass = "compact" | "medium" | "expanded" | "large" | "xlarge"

// The smallest window width, in rem, at which each class starts. Compact has no
// entry because it starts at 0. These numbers are written a second time as the
// `--breakpoint-window-*` tokens in `index.css`, because CSS cannot read a
// TypeScript constant; `scripts/checkDesignScales.mjs` fails `npm run lint`
// when the two lists differ. Rem, not pixels, so a reader who raises the
// browser's default text size gets the narrow layout sooner, in CSS and here.
export const WINDOW_WIDTH_CLASS_MINIMUM_REMS = {
  medium: 37.5,
  expanded: 52.5,
  large: 75,
  xlarge: 100,
} as const

// The classes from narrowest to widest, so a class can be compared by position.
const WINDOW_WIDTH_CLASSES_NARROWEST_FIRST: WindowWidthClass[] = ["compact", "medium", "expanded", "large", "xlarge"]

// The classes that need a media query, widest first, so the first one that
// matches is the window's class.
const WINDOW_WIDTH_CLASSES_WITH_QUERY_WIDEST_FIRST = ["xlarge", "large", "expanded", "medium"] as const

function mediaQueryListFor(windowWidthClass: keyof typeof WINDOW_WIDTH_CLASS_MINIMUM_REMS): MediaQueryList {
  return window.matchMedia(`(min-width: ${WINDOW_WIDTH_CLASS_MINIMUM_REMS[windowWidthClass]}rem)`)
}

function readWindowWidthClass(): WindowWidthClass {
  for (const windowWidthClass of WINDOW_WIDTH_CLASSES_WITH_QUERY_WIDEST_FIRST) {
    if (mediaQueryListFor(windowWidthClass).matches) {
      return windowWidthClass
    }
  }
  return "compact"
}

function subscribeToWindowWidthClass(onClassMayHaveChanged: () => void): () => void {
  const mediaQueryLists = WINDOW_WIDTH_CLASSES_WITH_QUERY_WIDEST_FIRST.map(mediaQueryListFor)
  for (const mediaQueryList of mediaQueryLists) {
    mediaQueryList.addEventListener("change", onClassMayHaveChanged)
  }
  return () => {
    for (const mediaQueryList of mediaQueryLists) {
      mediaQueryList.removeEventListener("change", onClassMayHaveChanged)
    }
  }
}

/**
 * The width class of the browser window, updated when the window is resized.
 *
 * The shell uses it to decide how the sidebar and the session drawer behave:
 * the CSS `window-*` variants can restyle an element, but only code can decide
 * to leave a whole panel out or to treat a pinned panel as an overlay.
 */
export function useWindowWidthClass(): WindowWidthClass {
  return useSyncExternalStore(subscribeToWindowWidthClass, readWindowWidthClass, () => "expanded")
}

function subscribeToWindowResize(onResize: () => void): () => void {
  window.addEventListener("resize", onResize)
  return () => window.removeEventListener("resize", onResize)
}

/**
 * The width of the browser window in pixels, updated on every resize.
 *
 * It exists for one calculation that needs a number and not a class: whether a
 * pinned session drawer would leave the page enough room. Use `useWindowWidthClass`
 * for everything else.
 */
export function useWindowWidthPixels(): number {
  return useSyncExternalStore(subscribeToWindowResize, () => window.innerWidth, () => 1440)
}

/**
 * Says whether `windowWidthClass` is `minimumClass` or wider.
 *
 * Example: `isWindowWidthAtLeast({ windowWidthClass: "medium", minimumClass: "expanded" })` is false.
 */
export function isWindowWidthAtLeast({
  windowWidthClass,
  minimumClass,
}: {
  windowWidthClass: WindowWidthClass
  minimumClass: WindowWidthClass
}): boolean {
  const windowIndex = WINDOW_WIDTH_CLASSES_NARROWEST_FIRST.indexOf(windowWidthClass)
  const minimumIndex = WINDOW_WIDTH_CLASSES_NARROWEST_FIRST.indexOf(minimumClass)
  return windowIndex >= minimumIndex
}
