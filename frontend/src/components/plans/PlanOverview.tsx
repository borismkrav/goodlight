import { useSameDayPlans } from "../../hooks/useSameDayPlans.ts"
import { PlanHero } from "../PlanHero.tsx"
import { ErrorMessage } from "../ErrorMessage.tsx"
import { DateTimeSubjectSection } from "./DateTimeSubjectSection.tsx"
import { PlanDescription } from "./description/PlanDescription.tsx"
import { ShootDetailsCard } from "./ShootDetailsCard.tsx"
import { SameDayPlansNotice } from "./SameDayPlansNotice.tsx"
import { ShootPlanSection } from "./ShootPlanSection.tsx"
import { usePlanSectionContext } from "./planSectionContext.ts"

// The Overview tab: the hero photo with the shoot details card beside it, the
// plan's optional description in a row of its own under them, and the Shoot plan
// beside the Date, time & subject section.
//
// A plan with no schedule yet shows only the photo, because the card and the two
// sections below it describe the schedule. Each fact can be changed with its
// pencil, so a change does not need the session.
//
// At `page-expanded` both rows use 12 columns with no gap, split 8 and 4: the
// hero ends where the card begins, and the vertical rule between the Shoot plan
// and the Date, time & subject section sits on that same line. The sections keep
// their own padding (`pr-6`, `pl-6`) to hold the text away from the rule.
export function PlanOverview() {
  const {
    plan,
    isSearchingForLocations,
    isScoutDisabled,
    onScoutLocations,
    photoDisplayModeErrorMessage,
    onChangePhotoDisplayMode,
    onUploadCustomImage,
  } = usePlanSectionContext()
  const hasShootSchedule = plan.shoot_schedule !== null
  const sameDayPlans = useSameDayPlans(plan)
  const heroPhotoClassName = hasShootSchedule
    ? "col-span-4 page-medium:col-span-8 page-expanded:rounded-r-none"
    : "col-span-full"

  return (
    <div className="flex flex-col gap-6">
      <div className="layout-grid page-expanded:gap-0">
        <div className={`${heroPhotoClassName} overflow-hidden rounded-shape-md shadow-raised`}>
          <PlanHero
            plan={plan}
            onChangePhotoDisplayMode={onChangePhotoDisplayMode}
            onUploadCustomImage={onUploadCustomImage}
          />
        </div>
        <ShootDetailsCard
          plan={plan}
          isSearchingForLocations={isSearchingForLocations}
          isScoutDisabled={isScoutDisabled}
          onScoutLocations={onScoutLocations}
          className="col-span-4 page-medium:col-span-8 page-expanded:col-span-4"
        />
      </div>
      {photoDisplayModeErrorMessage ? <ErrorMessage message={photoDisplayModeErrorMessage} /> : null}
      <SameDayPlansNotice sameDayPlans={sameDayPlans} ownWindow={plan.shoot_schedule} />
      <PlanDescription plan={plan} />
      {hasShootSchedule ? (
        <div className="layout-grid page-expanded:gap-0">
          <ShootPlanSection
            plan={plan}
            className="col-span-4 page-medium:col-span-8 page-expanded:pr-6"
          />
          <DateTimeSubjectSection
            plan={plan}
            isSearchingForLocations={isSearchingForLocations}
            className="col-span-4 page-medium:col-span-8 page-expanded:col-span-4 page-expanded:border-l page-expanded:border-surface-container-high page-expanded:pl-6"
          />
        </div>
      ) : null}
    </div>
  )
}
