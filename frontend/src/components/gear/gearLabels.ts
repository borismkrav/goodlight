import type { OwnedMountAdapter } from "../../api/types.ts"

// The words a gear card shows for a spec. The session's gear cards and the Gear
// page both use these, so a lens reads "24–70mm" and a body reads "Full Frame · 1.00×"
// in both places.

// The small grey chip each spec label sits in, on both kinds of card.
export const SPEC_CHIP_CLASS_NAME =
  "inline-flex items-center rounded-shape-xs bg-surface-container-high px-2 py-1 font-mono text-label-md text-on-surface-variant"

// "50mm" for a prime lens, "24–70mm" for a zoom.
export function focalRangeLabelOf(shortestFocalLengthMm: number, longestFocalLengthMm: number): string {
  if (shortestFocalLengthMm === longestFocalLengthMm) {
    return `${shortestFocalLengthMm}mm`
  }
  return `${shortestFocalLengthMm}–${longestFocalLengthMm}mm`
}

// "Prime" when the lens has one focal length, "Zoom" otherwise.
export function lensKindLabelOf(shortestFocalLengthMm: number, longestFocalLengthMm: number): string {
  return shortestFocalLengthMm === longestFocalLengthMm ? "Prime" : "Zoom"
}

// The named sensor formats a crop factor can fall into. Each range starts at
// `lowestCropFactor` and stops just below `highestCropFactor`. The ranges
// follow the crop factors Lensfun stores: 0.79 for a 44×33mm medium format
// body, 1.0 for full frame, 1.26–1.35 for APS-H, 1.5–1.74 for APS-C, 1.95–2.21
// for a Four Thirds sensor, and 2.66–2.94 for a 1-inch sensor. Gaps between
// ranges are left on purpose: a Canon PowerShot G1 X (1.85) has a 1.5-inch
// sensor, which is none of these, so it gets no format name.
const SENSOR_FORMAT_RANGES = [
  { formatName: "Medium Format", lowestCropFactor: 0, highestCropFactor: 0.95 },
  { formatName: "Full Frame", lowestCropFactor: 0.95, highestCropFactor: 1.05 },
  { formatName: "APS-H", lowestCropFactor: 1.2, highestCropFactor: 1.4 },
  { formatName: "APS-C", lowestCropFactor: 1.4, highestCropFactor: 1.8 },
  { formatName: "Four Thirds", lowestCropFactor: 1.95, highestCropFactor: 2.3 },
  { formatName: "1-inch", lowestCropFactor: 2.5, highestCropFactor: 3.0 },
]

// The sensor format name and the crop factor to two decimals, such as
// "Medium Format · 0.79×" or "APS-C · 1.53×". Two decimals keep a 0.79 medium
// format body from showing as 0.8. A crop factor outside every named range
// shows the factor alone, such as "1.85× crop".
export function sensorLabelOf(cropFactor: number): string {
  const cropFactorText = cropFactor.toFixed(2)
  const matchingFormatRange = SENSOR_FORMAT_RANGES.find(
    (formatRange) => cropFactor >= formatRange.lowestCropFactor && cropFactor < formatRange.highestCropFactor,
  )
  if (matchingFormatRange === undefined) {
    return `${cropFactorText}× crop`
  }
  return `${matchingFormatRange.formatName} · ${cropFactorText}×`
}

// "f/2.8" for the widest aperture of a lens.
export function apertureLabelOf(maxAperture: number): string {
  return `f/${maxAperture}`
}

// The filter thread is not in the catalog yet, so every lens shows "Ø --" until it is.
export function filterThreadLabelOf(filterThreadMm: number | null): string {
  return filterThreadMm === null ? "Ø --" : `Ø ${filterThreadMm}mm`
}

// "Autofocus", "Manual focus only", or null when it is not known.
export function autofocusLabelOf(keepsAutofocus: boolean | null): string | null {
  if (keepsAutofocus === true) {
    return "Autofocus"
  }
  if (keepsAutofocus === false) {
    return "Manual focus only"
  }
  return null
}

// The name of an adapter: its maker and model, or its two mounts when the
// person did not name the product.
export function mountAdapterNameOf(mountAdapter: OwnedMountAdapter): string {
  const productName = [mountAdapter.maker, mountAdapter.model].filter((namePart) => namePart !== null).join(" ")
  if (productName !== "") {
    return productName
  }
  return `${mountAdapter.from_mount_name} to ${mountAdapter.to_mount_name} adapter`
}
