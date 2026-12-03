import { planHasApprovedLocation } from "../../api/planStep.ts"
import { SolarTelemetryPlaceholder } from "../SolarTelemetryPlaceholder.tsx"
import { ShootConditionsPanels } from "../sun/ShootConditionsPanels.tsx"
import { usePlanSectionContext } from "./planSectionContext.ts"

// The Light & Weather tab: the sun chart and compass, then the weather chart,
// for the approved location and shoot window. Both read the sky and the forecast
// at that place, so before a location is approved the tab shows the placeholder
// that says what the charts will be.
export function PlanConditionsTab() {
  const { plan } = usePlanSectionContext()

  return planHasApprovedLocation(plan) ? <ShootConditionsPanels plan={plan} /> : <SolarTelemetryPlaceholder />
}
