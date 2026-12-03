import { Link, useNavigate } from "react-router-dom"
import type { PlanListItem } from "../api/types.ts"
import { SIDEBAR_COLLAPSED_YEARS_STORAGE_KEY, useCollapsedPlanYears } from "../hooks/useCollapsedPlanYears.ts"
import { usePlanActions, type PlanActions } from "../hooks/usePlanActions.ts"
import { notifyPlanListChanged } from "../planListChanges.ts"
import { plansMatchingFilters, usePlanListFilters } from "../planListFilters.ts"
import { Collapsible } from "./Collapsible.tsx"
import { HoverTooltip } from "./HoverTooltip.tsx"
import { FadeList, FadeListItem, PLAN_FADE_DURATION_SECONDS } from "./FadeInOut.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { InlineNameInput, usePlanTitleEditor, type PlanTitleEditor } from "./PlanTitle.tsx"
import { PlanDeleteDialog } from "./plans/PlanDeleteDialog.tsx"
import { PlanExportDialog } from "./plans/PlanExportDialog.tsx"
import { PlanHoverActions } from "./plans/PlanHoverActions.tsx"
import { isPlanGreyedOut, planListStatusOf, statusLabelFor } from "./plans/planStatusLabels.ts"
import { groupPlansByShootYear } from "./plans/planYearGroups.ts"
import { PlanYearHeader } from "./plans/PlanYearHeader.tsx"
import { ProgressiveRows } from "./plans/ProgressiveRows.tsx"
import { stripPlanSectionFromPathname } from "./plans/planSections.ts"
import { TruncatedText } from "./TruncatedText.tsx"

type SidebarPlanListProps = {
  sidebarPlans: PlanListItem[]
  pathname: string
}

type SidebarPlanRowProps = {
  sidebarPlan: PlanListItem
  pathname: string
  titleEditor: PlanTitleEditor
  planActions: PlanActions
}

// One plan in the left nav: its name as a link, or the rename input while it is
// being renamed. Archived and past plans are greyed out with an icon.
function SidebarPlanRow({ sidebarPlan, pathname, titleEditor, planActions }: SidebarPlanRowProps) {
  const planPath = `/plans/${sidebarPlan.plan_id}`
  const planIsCurrent = stripPlanSectionFromPathname(pathname) === planPath
  const isEditingPlanName = titleEditor.editingPlanId === sidebarPlan.plan_id
  const planIsGreyedOut = isPlanGreyedOut(sidebarPlan)
  const greyedOutIconName = sidebarPlan.is_archived ? "archive" : "history"
  let planLinkClassName = "text-on-surface-variant hover:text-on-surface"
  if (planIsGreyedOut) {
    planLinkClassName = "text-outline hover:text-on-surface-variant"
  }
  if (planIsCurrent) {
    planLinkClassName = "text-on-surface"
  }
  return (
    <FadeListItem element="li" fadeSeconds={PLAN_FADE_DURATION_SECONDS} className="group/plan relative">
      {isEditingPlanName ? (
        <div className="py-2 pr-2 pl-5">
          <InlineNameInput
            ariaLabel="Plan name"
            className="text-body-md"
            maxLength={200}
            draftName={titleEditor.draftPlanName}
            onDraftNameChange={titleEditor.setDraftPlanName}
            onSave={titleEditor.saveEditingPlanName}
            onCancel={titleEditor.cancelEditingPlanName}
          />
        </div>
      ) : (
        <>
          <HoverTooltip
            label={statusLabelFor(planListStatusOf(sidebarPlan))}
            className="flex w-full"
            isDisabled={!planIsGreyedOut}
          >
            <Link
              aria-current={planIsCurrent ? "page" : undefined}
              className={`flex min-w-0 flex-1 items-center gap-2 py-2 pr-2 pl-5 text-body-md transition-colors ${planLinkClassName}`}
              to={planPath}
            >
              {planIsGreyedOut ? (
                <MaterialIcon size="xs" name={greyedOutIconName} className="shrink-0" />
              ) : null}
              <TruncatedText text={sidebarPlan.plan_name} className="min-w-0" />
            </Link>
          </HoverTooltip>
          <span className="absolute top-1/2 right-1 -translate-y-1/2">
            <PlanHoverActions
              plan={sidebarPlan}
              titleEditor={titleEditor}
              planActions={planActions}
              hiddenClassName="opacity-0 group-hover/plan:opacity-100 focus-within:opacity-100"
            />
          </span>
        </>
      )}
      {isEditingPlanName && titleEditor.nameSaveError ? (
        <p className="pr-2 pb-2 pl-5 text-label-md text-error">{titleEditor.nameSaveError}</p>
      ) : null}
    </FadeListItem>
  )
}

// The plans listed under "Plans" in the left nav. Hovering a row shows the
// shared `PlanHoverActions` (rename, archive, "more options"). The list follows
// the plans page's Filters menu, so both lists show the same plans; archived and
// past plans are greyed out with an icon. Plans are split into one section per
// shoot year, oldest first like the server's order, and each year can be
// collapsed. The plans page also reloads when any of these change, because they
// all call `notifyPlanListChanged`.
export function SidebarPlanList({ sidebarPlans, pathname }: SidebarPlanListProps) {
  const navigate = useNavigate()
  const { planListFilters } = usePlanListFilters()
  const visibleSidebarPlans = plansMatchingFilters(sidebarPlans, planListFilters)
  const planYearGroups = groupPlansByShootYear(visibleSidebarPlans, "asc")
  const { isYearCollapsed, toggleYearCollapsed } = useCollapsedPlanYears(SIDEBAR_COLLAPSED_YEARS_STORAGE_KEY)

  const titleEditor = usePlanTitleEditor({
    planNameForId: (planId) => {
      const matchingPlan = sidebarPlans.find((sidebarPlan) => sidebarPlan.plan_id === planId)
      return matchingPlan === undefined ? null : matchingPlan.plan_name
    },
    onPlanRenamed: () => notifyPlanListChanged(),
  })
  const planActions = usePlanActions({
    onPlanDeleted: (deletedPlanId) => {
      if (titleEditor.editingPlanId === deletedPlanId) {
        titleEditor.cancelEditingPlanName()
      }
      // The deleted plan's page no longer exists, so leave it.
      if (stripPlanSectionFromPathname(pathname) === `/plans/${deletedPlanId}`) {
        navigate("/plans")
      }
    },
  })

  return (
    <>
      <ul className="mt-2 ml-5 border-l border-on-surface/15">
        <FadeList>
          {planYearGroups.map((planYearGroup) => {
            const yearIsCollapsed = isYearCollapsed(planYearGroup.yearKey)
            return (
              <FadeListItem key={planYearGroup.yearKey} element="li" fadeSeconds={PLAN_FADE_DURATION_SECONDS}>
                <PlanYearHeader
                  variant="sidebar"
                  yearLabel={planYearGroup.yearLabel}
                  planCount={planYearGroup.plans.length}
                  isCollapsed={yearIsCollapsed}
                  onToggleCollapsed={() => toggleYearCollapsed(planYearGroup.yearKey)}
                />
                <Collapsible isOpen={!yearIsCollapsed}>
                  <ul>
                    <ProgressiveRows
                      rows={planYearGroup.plans}
                      endMarkerElement="li"
                      renderRow={(sidebarPlan) => (
                        <SidebarPlanRow
                          key={sidebarPlan.plan_id}
                          sidebarPlan={sidebarPlan}
                          pathname={pathname}
                          titleEditor={titleEditor}
                          planActions={planActions}
                        />
                      )}
                    />
                  </ul>
                </Collapsible>
              </FadeListItem>
            )
          })}
        </FadeList>
      </ul>
      {planActions.archiveErrorMessage ? (
        <p role="alert" className="mt-1 ml-5 pr-2 pl-5 text-label-md text-error">
          {planActions.archiveErrorMessage}
        </p>
      ) : null}
      <PlanDeleteDialog planActions={planActions} />
      <PlanExportDialog planActions={planActions} />
    </>
  )
}
