import type { TimelineActivityKind, TimelineEntryKind } from "../../../api/timelineTypes.ts"

// The words, icons, and colors the Shoot Day tab uses for each kind of block.
// The chart's blocks, the palette, and the list's rows read them from here, so a
// travel block is the same icon and the same blue in every place. Creative
// blocks (a shot, a whole setup) take the app's amber accent, and production
// activities take quiet greys, blue, and green, so the two groups are told apart
// at a glance.

export const entryKindLabels: Record<TimelineEntryKind, string> = {
  shot: "Shot",
  shot_setup: "Setup",
  arrive: "Arrive",
  lighting_setup: "Lighting setup",
  travel: "Travel",
  break: "Break",
  packup: "Pack up",
  other: "Other",
}

// The activities a person can add, in the order a shoot day usually runs, so
// the form's list reads like one.
export const activityKindsInDayOrder: TimelineActivityKind[] = [
  "arrive",
  "lighting_setup",
  "travel",
  "break",
  "packup",
  "other",
]

export const entryKindIconNames: Record<TimelineEntryKind, string> = {
  shot: "photo_camera",
  shot_setup: "collections",
  arrive: "pin_drop",
  lighting_setup: "lightbulb",
  travel: "directions_car",
  break: "coffee",
  packup: "inventory_2",
  other: "more_horiz",
}

// The border, fill, and text color of a block on the chart.
export const entryKindBlockClassNames: Record<TimelineEntryKind, string> = {
  shot: "border-primary-container/50 bg-primary-container/25 text-primary",
  shot_setup: "border-primary-container/60 bg-primary-container/10 text-primary",
  arrive: "border-surface-container-high bg-surface-container-high text-on-surface",
  lighting_setup: "border-surface-container-high bg-surface-container-high text-on-surface",
  travel: "border-info/40 bg-info/15 text-info",
  break: "border-tertiary/40 bg-tertiary/15 text-tertiary",
  packup: "border-surface-container-high bg-surface-container-high text-on-surface",
  other: "border-surface-container-high bg-surface-container text-on-surface-variant",
}

// The fill of each light zone on the chart's light track, from the same chart
// tokens the sun chart uses, so the morning blue hour is the blue of the
// blue-hour band there.
export const lightZoneClassNames = {
  golden_hour_morning: "bg-primary-container/20 text-primary",
  blue_hour_morning: "bg-chart-blue-hour/25 text-chart-blue-hour",
  midday: "bg-chart-daylight/15 text-chart-daylight",
  golden_hour_evening: "bg-primary-container/20 text-primary",
  blue_hour_evening: "bg-chart-blue-hour/25 text-chart-blue-hour",
  night: "bg-chart-night/15 text-chart-night",
} as const

// The named lights the chart draws above the schedule. A block is placed at a
// time and not at a light, so these only tell the person which light falls at
// which hour.
export type LightZoneKind = keyof typeof lightZoneClassNames

export const lightZoneLabels: Record<LightZoneKind, string> = {
  golden_hour_morning: "Morning golden hour",
  blue_hour_morning: "Morning blue hour",
  midday: "Midday",
  golden_hour_evening: "Evening golden hour",
  blue_hour_evening: "Evening blue hour",
  night: "Night",
}

export const lightZoneIconNames: Record<LightZoneKind, string> = {
  golden_hour_morning: "wb_sunny",
  blue_hour_morning: "nights_stay",
  midday: "light_mode",
  golden_hour_evening: "wb_sunny",
  blue_hour_evening: "nights_stay",
  night: "dark_mode",
}
