// The motion timings written for code that animates with the `motion` library.
// `motion` takes seconds and a curve as four numbers, and cannot read a CSS
// variable, so these are the same values as `--duration-*` and `--ease-*` in
// `index.css`, written the way `motion` wants them. CSS transitions use the
// classes `duration-short`, `duration-medium`, `duration-long`,
// `ease-standard` and `ease-emphasized` instead.
//
// There are two copies of each number, one here and one in the stylesheet.
// `scripts/checkDesignScales.mjs` compares them and fails `npm run lint` when
// they differ, so a change to one must be made in the other too.

// A small change, such as a color or a highlight sliding between two buttons.
export const MOTION_DURATION_SHORT_SECONDS = 0.15

// A change the eye should follow, such as a card or a menu appearing.
export const MOTION_DURATION_MEDIUM_SECONDS = 0.25

// A large change, such as a side panel opening.
export const MOTION_DURATION_LONG_SECONDS = 0.35

// A curve for things that stay on screen: it starts at a steady pace and slows
// down at the end.
export const MOTION_EASE_STANDARD = [0.2, 0, 0, 1] as const

// A curve for large movement: it starts fast and slows down a lot at the end,
// so a panel settles into place instead of stopping abruptly.
export const MOTION_EASE_EMPHASIZED = [0.32, 0.72, 0, 1] as const
