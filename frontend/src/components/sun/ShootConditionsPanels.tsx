import { useState } from "react"
import type { Plan } from "../../api/types.ts"
import { WeatherPanel } from "../weather/WeatherPanel.tsx"
import { conditionsRefreshKeyOf } from "./conditionsRefreshKey.ts"
import { SunTelemetryPanel } from "./SunTelemetryPanel.tsx"

type Scrub = {
  // Which approved place and schedule this time belongs to.
  refreshKey: string
  timeMilliseconds: number
}

type ShootConditionsPanelsProps = {
  plan: Plan
}

// The sun section and the weather section of the plan screen. They share one
// selected time, kept here because this is their common parent: dragging the
// sun, the weather marker, or a key time moves all of them together. Until the
// user first drags, each panel shows the middle of the shoot window. A time
// chosen for an earlier place or schedule is ignored, so a new approval or a
// new schedule starts from the middle again.
export function ShootConditionsPanels({ plan }: ShootConditionsPanelsProps) {
  const refreshKey = conditionsRefreshKeyOf(plan)
  const [scrub, setScrub] = useState<Scrub | null>(null)
  const selectedTimeMilliseconds = scrub !== null && scrub.refreshKey === refreshKey ? scrub.timeMilliseconds : null

  function selectTimeMilliseconds(timeMilliseconds: number) {
    setScrub({ refreshKey, timeMilliseconds })
  }

  return (
    <div className="flex flex-col gap-4">
      <SunTelemetryPanel
        plan={plan}
        selectedTimeMilliseconds={selectedTimeMilliseconds}
        onSelectTimeMilliseconds={selectTimeMilliseconds}
      />
      <WeatherPanel
        plan={plan}
        selectedTimeMilliseconds={selectedTimeMilliseconds}
        onSelectTimeMilliseconds={selectTimeMilliseconds}
      />
    </div>
  )
}
