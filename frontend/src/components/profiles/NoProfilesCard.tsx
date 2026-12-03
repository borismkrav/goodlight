import { Link } from "react-router-dom"
import { MaterialIcon } from "../MaterialIcon.tsx"

// The home page card shown when `planner.person` has no rows. It offers one
// action, creating a profile, because nothing else in the app works without
// a person.
export function NoProfilesCard() {
  return (
    <div data-collision-surface className="pointer-events-auto relative mx-4 mt-24 w-full max-w-md overflow-hidden rounded-shape-lg border border-surface-container-high bg-surface/95 p-6 shadow-overlay shadow-primary-container/10 backdrop-blur-2xl window-medium:p-7">
      <div className="flex flex-col items-center py-2 text-center">
        <div className="relative mb-5 flex items-center justify-center">
          <div
            className="absolute h-20 w-20 motion-safe:animate-spin rounded-full border border-dashed border-primary-container/30"
            style={{ animationDuration: "20s" }}
          />
          <div
            className="absolute h-16 w-16 motion-safe:animate-ping rounded-full bg-primary-container/10 opacity-40"
            style={{ animationDuration: "3s" }}
          />
          <div className="relative flex h-14 w-14 items-center justify-center rounded-shape-lg border border-surface-container-high bg-surface-container-lowest text-primary-container inset-shadow-sm">
            <MaterialIcon size="lg" name="camera" />
          </div>
        </div>
        <h3 className="mb-2 text-title-md font-semibold tracking-tight text-on-surface window-medium:text-title-lg">
          No creatives in the field.
        </h3>
        <Link
          to="/onboarding/1"
          className="flex w-full items-center justify-center gap-2 rounded-shape-md bg-primary-container px-5 py-3 text-label-lg tracking-tight text-on-primary-container transition-all hover:bg-primary-fixed-dim active:scale-[0.99]"
        >
          <span>Create Your Profile</span>
        </Link>
      </div>
    </div>
  )
}
