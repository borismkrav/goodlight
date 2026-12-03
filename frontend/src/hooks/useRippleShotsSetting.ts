import { useState } from "react"
import { errorText } from "../api/apiClient.ts"
import { setPlanRippleShots } from "../api/planClient.ts"
import type { Plan } from "../api/types.ts"
import { useSessionPanel } from "../contexts/sessionPanelContext.ts"

// The plan's "Ripple shots" switch. The switch changes at once and the choice is
// saved on the plan, so every visit to the Shoot Day uses it and it never leaks to
// another plan. The Shoot Day reads `plan.ripple_shots` and reacts the moment it
// changes. If the save fails, the switch goes back to the stored value and the
// reason is shown. `showUpdatedPlan` puts the new copy of the plan where the page
// and the session panel share it, the same way the hero's photo toggle does.
export function useRippleShotsSetting(plan: Plan) {
  const { showUpdatedPlan } = useSessionPanel()
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  function changeRippleShots(rippleShots: boolean) {
    const storedRippleShots = plan.ripple_shots
    if (storedRippleShots === rippleShots) {
      return
    }
    setErrorMessage(null)
    showUpdatedPlan({ ...plan, ripple_shots: rippleShots })
    setPlanRippleShots(plan.plan_id, rippleShots).catch((error: unknown) => {
      showUpdatedPlan({ ...plan, ripple_shots: storedRippleShots })
      setErrorMessage(errorText(error, "The Ripple shots setting could not be saved."))
    })
  }

  return { rippleShots: plan.ripple_shots, errorMessage, changeRippleShots }
}
