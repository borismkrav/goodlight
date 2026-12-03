import { useState } from "react"
import { googleMapsDirectionsUrlOf } from "../../api/googleMapsDirections.ts"
import type { Plan } from "../../api/types.ts"
import { AGENT_WORK_ICON_NAME } from "../agentWorkIcon.ts"
import { Button } from "../Button.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { LocationSection } from "./ShootDetailSections.tsx"
import { canEditShootSchedule, canEnterLocation, shootPlaceLinesOf } from "./shootDetailLines.ts"

const LOCATION_BUTTON_CLASS_NAME =
  "flex w-fit cursor-pointer items-center gap-3 rounded-shape-sm border border-on-photo/15 px-4 h-control-lg text-label-lg text-on-surface transition-colors hover:bg-surface-container-high disabled:cursor-not-allowed disabled:opacity-50"

type ShootDetailsCardProps = {
  plan: Plan
  isSearchingForLocations: boolean
  // True while a session message is sending, so a new location search cannot start.
  isScoutDisabled: boolean
  onScoutLocations: () => void
  // Layout classes from the grid the card sits in, such as its column span.
  className: string
}

// The card beside the hero photo on the Overview: the location with a link to
// directions, and a button row that stays on the card once the schedule is
// confirmed, with "Set location" also shown while the schedule is still collected
// in the session. "Set location" (then "Change location" once one is approved) opens
// the Enter location popover, and "Scout Locations" sends the search to the
// agent session. While a search runs, or on an archived or past plan, the buttons
// are disabled instead of hidden, so the row does not appear and disappear.
//
// This component holds whether the popover is open. The popover saves the new
// location itself. The card has no clipping edge, because the popover hangs below
// the row that opened it and may extend past the card.
export function ShootDetailsCard({
  plan,
  isSearchingForLocations,
  isScoutDisabled,
  onScoutLocations,
  className,
}: ShootDetailsCardProps) {
  const [isEnteringLocation, setIsEnteringLocation] = useState(false)

  const shootSchedule = plan.shoot_schedule
  if (shootSchedule === null) {
    return null
  }
  const canPickLocation = canEnterLocation(plan, isSearchingForLocations)
  const showsSetLocationButton = canEnterLocation(plan, false)
  const showsScoutButton = canEditShootSchedule(plan, false)
  const hasPickedLocation = plan.location_approved_at !== null && plan.shoot_location !== null

  return (
    // While the location popover is open, the card takes the `layer-menu` layer.
    // The card has a blur, which makes it its own stacking context, so the layer
    // of the popover only ranks it among things inside the card. Raising the whole
    // card lets the popover draw over the sections that follow the hero.
    <div className={`${className} ${isEnteringLocation ? "relative layer-menu" : ""}`}>
      <div className="flex h-full flex-col gap-4 rounded-shape-md border border-on-photo/10 bg-surface-container-low/70 p-6 shadow-raised backdrop-blur-md page-expanded:rounded-l-none">
        <LocationSection
          planId={plan.plan_id}
          placeLines={shootPlaceLinesOf(plan, shootSchedule)}
          directionsUrl={googleMapsDirectionsUrlOf(plan)}
          isEditable={canPickLocation}
          isEnteringLocation={isEnteringLocation}
          onStartEnteringLocation={() => setIsEnteringLocation(true)}
          onStopEnteringLocation={() => setIsEnteringLocation(false)}
        />
        {showsSetLocationButton || showsScoutButton ? (
          <div className="mt-auto flex flex-wrap items-center gap-3 border-t border-surface-container-high pt-4">
            {showsSetLocationButton ? (
              <Button
                type="button"
                disabled={!canPickLocation}
                className={LOCATION_BUTTON_CLASS_NAME}
                onClick={() => setIsEnteringLocation(true)}
              >
                <MaterialIcon size="md" name="location_on" className="text-primary" />
                <span>{hasPickedLocation ? "Change location" : "Set location"}</span>
              </Button>
            ) : null}
            {showsScoutButton ? (
              <Button
                type="button"
                disabled={isScoutDisabled || isSearchingForLocations}
                className={LOCATION_BUTTON_CLASS_NAME}
                onClick={onScoutLocations}
              >
                <MaterialIcon size="md" name={AGENT_WORK_ICON_NAME} className="text-primary" />
                <span>Scout Locations</span>
              </Button>
            ) : null}
          </div>
        ) : null}
      </div>
    </div>
  )
}
