// The timing both side panels use to open and close: the session drawer on the
// right and the navigation sidebar on the left. Keeping it in one place makes
// the two panels move the same way, so neither feels faster or stiffer.

import { MOTION_DURATION_LONG_SECONDS, MOTION_DURATION_SHORT_SECONDS, MOTION_EASE_EMPHASIZED } from "./motionTokens.ts"

// How long the panel frame takes to grow or shrink between its closed and open
// width. A panel is a large change, so it takes the long motion duration.
export const PANEL_TOGGLE_DURATION_SECONDS = MOTION_DURATION_LONG_SECONDS

// A cubic-bezier curve that starts fast and slows down at the end, so the
// panel settles into place instead of stopping abruptly. It is the emphasized
// curve from `motionTokens.ts`.
export const PANEL_TOGGLE_EASE = MOTION_EASE_EMPHASIZED

// How long the old contents take to fade out. The new contents then fade in
// over the same time, so the two never overlap while the frame is resizing.
export const PANEL_CONTENT_FADE_SECONDS = MOTION_DURATION_SHORT_SECONDS

// How long the pointer must stay over a collapsed panel before it opens as an
// overlay. Both panels use it, so brushing the pointer past either rail on the
// way to something else does not slide a panel open.
export const PANEL_HOVER_OPEN_DELAY_MS = 500
