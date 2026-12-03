import type { ShotCaptureStatus, ShotType } from "../../../api/shotTypes.ts"

// The words, icons, and colors the Shots tab uses for a shot's framing and how
// far it has got on the shoot day. The shot cards and the shot form read them
// from here, so "Close-up" is the same words and the same icon in both places.

export const shotTypeLabels: Record<ShotType, string> = {
  establishing: "Establishing",
  wide: "Wide",
  full_length: "Full-length",
  medium: "Medium",
  close_up: "Close-up",
  detail: "Detail",
}

// The icon on a framing chip, from the widest framing to the tightest.
export const shotTypeIconNames: Record<ShotType, string> = {
  establishing: "landscape",
  wide: "crop_landscape",
  full_length: "accessibility_new",
  medium: "person",
  close_up: "face",
  detail: "zoom_in",
}

// From the widest framing to the tightest, so the form's list reads that way.
export const shotTypesFromWidestToTightest: ShotType[] = [
  "establishing",
  "wide",
  "full_length",
  "medium",
  "close_up",
  "detail",
]

export const captureStatusLabels: Record<ShotCaptureStatus, string> = {
  planned: "Planned",
  captured: "Captured",
  skipped: "Skipped",
}

// In the order a shot moves through them on the shoot day.
export const captureStatusesInOrder: ShotCaptureStatus[] = ["planned", "captured", "skipped"]

export const captureStatusIconNames: Record<ShotCaptureStatus, string> = {
  planned: "radio_button_unchecked",
  captured: "check_circle",
  skipped: "block",
}

// The chip color of each status. Captured is the green the progress bar uses.
export const captureStatusChipClassNames: Record<ShotCaptureStatus, string> = {
  planned: "bg-surface-container-high text-on-surface",
  captured: "bg-tertiary/15 text-tertiary",
  skipped: "bg-surface-container-high text-outline",
}
