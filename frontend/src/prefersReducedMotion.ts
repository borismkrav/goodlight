const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)"

// True when the person asked their operating system for less motion. Code that
// runs outside React's drawing, such as the landing page's canvas, reads it here.
export function readPrefersReducedMotion(): boolean {
  return window.matchMedia(REDUCED_MOTION_QUERY).matches
}

// Calls `onPreferenceChange` with the new value each time the person changes the
// operating system setting while the page is open, and returns the function that
// stops listening. The `motion` library's own `useReducedMotion` reads the
// setting once and never updates, which is why the landing page listens itself.
export function subscribeToReducedMotionPreference(onPreferenceChange: (prefersReducedMotion: boolean) => void): () => void {
  const mediaQueryList = window.matchMedia(REDUCED_MOTION_QUERY)
  function handleChange(changeEvent: MediaQueryListEvent) {
    onPreferenceChange(changeEvent.matches)
  }
  mediaQueryList.addEventListener("change", handleChange)
  return () => mediaQueryList.removeEventListener("change", handleChange)
}
