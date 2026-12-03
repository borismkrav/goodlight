import type { Plan } from "../../../api/types.ts"
import { useRippleShotsSetting } from "../../../hooks/useRippleShotsSetting.ts"
import { ErrorMessage } from "../../ErrorMessage.tsx"
import { HoverTooltip } from "../../HoverTooltip.tsx"
import { ToggleSwitch } from "../../ToggleSwitch.tsx"

type RippleShotsToggleProps = {
  plan: Plan
}

const RIPPLE_SHOTS_EXPLANATION =
  "When enabled, moving or resizing a scheduled shot automatically shifts later shots to preserve their spacing. When disabled, you'll be asked whether to shift later shots each time your change would affect them."

// The plan's "Ripple shots" switch, small enough to sit in the row of chart
// controls. It is off for a new plan. The Shoot Day reads the saved value and
// follows it at once, so flipping the switch changes what the next move or resize
// does without leaving the tab. What the setting does is in a tooltip on its
// name only, not on the switch, so the row stays one line tall.
export function RippleShotsToggle({ plan }: RippleShotsToggleProps) {
  const { rippleShots, errorMessage, changeRippleShots } = useRippleShotsSetting(plan)
  return (
    <>
      <div className="flex items-center gap-3">
        <ToggleSwitch isOn={rippleShots} label="Ripple shots" onToggle={changeRippleShots} />
        <HoverTooltip label={RIPPLE_SHOTS_EXPLANATION}>
          <span className="text-label-lg font-medium text-on-surface">Ripple shots</span>
        </HoverTooltip>
      </div>
      {errorMessage === null ? null : <ErrorMessage message={errorMessage} />}
    </>
  )
}
