import { minuteToRems, type MinuteRange } from "../../../schedule/scheduleMinutes.ts"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { lightZoneClassNames, lightZoneIconNames, lightZoneLabels } from "./dayLabels.ts"
import type { LightZone } from "./shootDayLightMath.ts"

type LightZoneBandProps = {
  lightZone: LightZone
  range: MinuteRange
  remsPerHour: number
}

// One stretch of the day with a named light, on the context track above the
// schedule. It fills the width of its time range and shows the light's name, so
// a block's time can be read against it. It is not interactive and never covers
// a block.
export function LightZoneBand({ lightZone, range, remsPerHour }: LightZoneBandProps) {
  const lightLabel = lightZoneLabels[lightZone.lightZoneKind]
  const zoneClassName = lightZoneClassNames[lightZone.lightZoneKind]
  const iconName = lightZoneIconNames[lightZone.lightZoneKind]
  const startRems = minuteToRems(lightZone.range.startMinutes, range.startMinutes, remsPerHour)
  const endRems = minuteToRems(lightZone.range.endMinutes, range.startMinutes, remsPerHour)

  return (
    <div
      role="img"
      aria-label={lightLabel}
      title={lightLabel}
      className={`absolute inset-y-0 flex items-center gap-1 overflow-hidden rounded-shape-sm px-2 text-left ${zoneClassName}`}
      style={{ left: `${startRems}rem`, width: `${endRems - startRems}rem` }}
    >
      <MaterialIcon size="sm" name={iconName} className="shrink-0" />
      <TruncatedText text={lightLabel} className="min-w-0 flex-1 text-label-md font-medium" />
    </div>
  )
}
