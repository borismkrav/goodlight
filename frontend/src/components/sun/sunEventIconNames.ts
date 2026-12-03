import type { SunEventKind } from "../../api/types.ts"

// The Material icon each key time of the day is shown with, on the plan screen
// and in the PDF.
export const sunEventIconNames: Record<SunEventKind, string> = {
  sunrise: "wb_twilight",
  sunset: "wb_twilight",
  morning_golden_hour: "flare",
  evening_golden_hour: "flare",
  morning_blue_hour: "bedtime",
  evening_blue_hour: "bedtime",
}
