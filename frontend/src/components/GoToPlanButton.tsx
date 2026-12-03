import { useNavigate } from "react-router-dom"
import { Button } from "./Button.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { MetallicSweepBorder } from "./MetallicSweepBorder.tsx"

type GoToPlanButtonProps = {
  planId: string
  // True draws the large call-to-action look, with the sweeping metallic
  // border that the Scout Locations button has. False draws the small button
  // for the bar above a plan session.
  isProminent?: boolean
}

// The "Go to Plan" button. It opens the plan's page. The bar above a plan session
// uses the small look, and the confirmed-schedule message uses the prominent
// look, because opening the plan is the next step there.
export function GoToPlanButton({ planId, isProminent = false }: GoToPlanButtonProps) {
  const navigate = useNavigate()
  const openPlan = () => navigate(`/plans/${planId}`)

  if (isProminent) {
    return (
      <MetallicSweepBorder isSweeping>
        <Button
          type="button"
          className="inline-flex cursor-pointer items-center gap-2 rounded-shape-sm bg-primary-container px-6 h-control-lg text-title-sm font-semibold text-on-primary-container shadow-raised transition-all hover:bg-primary-fixed-dim"
          onClick={openPlan}
        >
          <span>Go to Plan</span>
          <MaterialIcon size="md" name="arrow_forward" />
        </Button>
      </MetallicSweepBorder>
    )
  }

  return (
    <Button
      type="button"
      className="flex shrink-0 cursor-pointer items-center gap-1 rounded-shape-sm border border-primary/30 bg-primary-container/20 px-2 py-1 text-label-md font-medium text-primary transition-colors hover:bg-primary-container/30"
      onClick={openPlan}
    >
      Go to Plan
      <MaterialIcon size="xs" name="arrow_forward" />
    </Button>
  )
}
