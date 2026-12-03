import { MOTION_DURATION_MEDIUM_SECONDS, MOTION_EASE_STANDARD } from "../motionTokens.ts"

// A full-window loading screen appears only after this long. Most profile
// checks and page loads finish in a fraction of that, and a skeleton that
// flashed for a moment on every refresh would look like a glitch. When the wait
// is longer, the screen fades in, so a slow server always gets visible feedback.
const LOADING_FEEDBACK_DELAY_SECONDS = 0.2

// The fade-in shared by every full-window loading screen: invisible at first,
// visible after the delay. The element is in the page from the start, so a
// screen reader announces it at once, and only the sighted view waits.
export const LOADING_FEEDBACK_FADE_IN = {
  initial: { opacity: 0 },
  animate: { opacity: 1 },
  transition: {
    delay: LOADING_FEEDBACK_DELAY_SECONDS,
    duration: MOTION_DURATION_MEDIUM_SECONDS,
    ease: MOTION_EASE_STANDARD,
  },
} as const
