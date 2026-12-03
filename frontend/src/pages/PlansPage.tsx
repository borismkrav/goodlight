import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { errorText } from "../api/apiClient.ts"
import type { Plan, PlanListItem } from "../api/types.ts"
import { PLANS_PAGE_COLLAPSED_YEARS_STORAGE_KEY, useCollapsedPlanYears } from "../hooks/useCollapsedPlanYears.ts"
import { usePersistedPlanView } from "../hooks/usePersistedPlanView.ts"
import { usePlanActions } from "../hooks/usePlanActions.ts"
import { useSharedResource } from "../hooks/useSharedResource.ts"
import { planListStore } from "../planListStore.ts"
import {
  countPlansByStep,
  plansMatchingFilters,
  plansMatchingSearchText,
  usePlanListFilters,
} from "../planListFilters.ts"
import { describeHiddenPlans, describeHiddenSearchMatches, summarizeHiddenPlans } from "../hiddenPlanSummary.ts"
import { useSessionPanel } from "../contexts/sessionPanelContext.ts"
import { SearchInput } from "../components/SearchInput.tsx"
import { PAGE_CONTENT_WIDTH_CLASS_NAME } from "../components/pageWidth.ts"
import { FadeList, FadeListItem, PLAN_FADE_DURATION_SECONDS } from "../components/FadeInOut.tsx"
import { Collapsible } from "../components/Collapsible.tsx"
import { ErrorMessage } from "../components/ErrorMessage.tsx"
import { MaterialIcon } from "../components/MaterialIcon.tsx"
import { usePlanTitleEditor } from "../components/PlanTitle.tsx"
import { PlanFilterMenu } from "../components/PlanFilterMenu.tsx"
import { BlankFrameIllustration } from "../components/plans/BlankFrameIllustration.tsx"
import { PlanCalendar } from "../components/plans/calendar/PlanCalendar.tsx"
import { PlanDeleteDialog } from "../components/plans/PlanDeleteDialog.tsx"
import { PlanExportDialog } from "../components/plans/PlanExportDialog.tsx"
import {
  PlanCard,
  PlanListRow,
  PlanViewToggle,
  SortableHeader,
  planImageColumnClassName,
  planRowActionsClassName,
  type PlanListRowProps,
} from "../components/plans/planListParts.tsx"
import { nextPlanSort, sortedPlans, type PlanSort, type PlanSortKey } from "../components/plans/planSorting.ts"
import { groupPlansByShootYear, planYearOrderFor } from "../components/plans/planYearGroups.ts"
import { PlanYearHeader } from "../components/plans/PlanYearHeader.tsx"
import { ProgressiveRows } from "../components/plans/ProgressiveRows.tsx"
import { Button } from "../components/Button.tsx"

const NEW_PLAN_BUTTON_CLASS_NAME =
  "flex cursor-pointer items-center gap-2 rounded-shape-sm bg-primary-container px-4 h-control-md text-label-lg text-on-primary-container ring-1 ring-primary-container/25 transition-all hover:bg-primary-fixed-dim"

// The smaller button in the empty state that turns one hidden kind of plan back on.
const SHOW_HIDDEN_PLANS_BUTTON_CLASS_NAME =
  "flex cursor-pointer items-center gap-2 rounded-shape-sm border border-surface-container-high bg-surface-container-low px-4 h-control-md text-label-lg text-on-surface transition-colors hover:border-primary/50"

// The app's first screen: every plan of the person as a list, cards, or a
// calendar. The Filters menu decides which plans all three views show, and the
// left nav follows the same filters. The search box narrows all three views
// further, on this page only. The list and the cards split the plans into
// one section per shoot year, and the user can collapse a whole year. New Plan
// opens a draft session in the session panel, and the plan is created by the first
// message sent there.
export function PlansPage() {
  const navigate = useNavigate()
  const { startNewPlan } = useSessionPanel()
  const { planView, changePlanView } = usePersistedPlanView()
  const [planSort, setPlanSort] = useState<PlanSort | null>(null)
  // The plan list is shared with the left nav and loads once, so opening this
  // page right after another page shows it without a request.
  const { data: plans, loadError } = useSharedResource(planListStore)
  const loadErrorMessage = loadError === null ? null : errorText(loadError, "The plans could not be loaded.")
  const { planListFilters, setSelectedPlanSteps, setShowArchivedPlans, setShowPastPlans, setShootDateRange } =
    usePlanListFilters()
  const [searchText, setSearchText] = useState("")
  const [optionsMenuPlanId, setOptionsMenuPlanId] = useState<string | null>(null)
  const { isYearCollapsed, toggleYearCollapsed } = useCollapsedPlanYears(PLANS_PAGE_COLLAPSED_YEARS_STORAGE_KEY)
  // Swaps one plan in the shared list for its updated copy, so the left nav
  // shows the new name too.
  function replacePlan(updatedPlan: Plan) {
    planListStore.updateData((currentPlans) =>
      currentPlans.map((currentPlan) => (currentPlan.plan_id === updatedPlan.plan_id ? updatedPlan : currentPlan)),
    )
  }
  const titleEditor = usePlanTitleEditor({
    planNameForId: (planId) => {
      const matchingPlan = plans?.find((plan) => plan.plan_id === planId)
      return matchingPlan === undefined ? null : matchingPlan.plan_name
    },
    onPlanRenamed: replacePlan,
  })
  const planActions = usePlanActions({
    onPlanDeleted: (deletedPlanId) => {
      if (titleEditor.editingPlanId === deletedPlanId) {
        titleEditor.cancelEditingPlanName()
      }
    },
  })

  function sortByColumn(sortKey: PlanSortKey) {
    setPlanSort((currentSort) => nextPlanSort(currentSort, sortKey))
  }

  function retryLoadPlans() {
    planListStore.reload()
  }

  function openPlan(planId: string) {
    if (titleEditor.editingPlanId === planId) {
      return
    }
    navigate(`/plans/${planId}`)
  }

  // The props a list row and a card both take, so the two views stay in step.
  function planRowPropsFor(plan: PlanListItem, planIndex: number): PlanListRowProps {
    return {
      plan,
      planIndex,
      titleEditor,
      onOpenPlan: openPlan,
      isArchivePending: planActions.archivingPlanId === plan.plan_id,
      isOptionsMenuOpen: optionsMenuPlanId === plan.plan_id,
      onArchivePlan: (planToArchive) => {
        void planActions.archivePlan(planToArchive)
      },
      onToggleOptionsMenu: (planId) => {
        setOptionsMenuPlanId((currentPlanId) => (currentPlanId === planId ? null : planId))
      },
      onCloseOptionsMenu: () => setOptionsMenuPlanId(null),
      onAskToExportPlan: planActions.askToExportPlan,
      onAskToDeletePlan: planActions.askToDeletePlan,
    }
  }

  const loadedPlans = plans ?? []
  const filteredPlans = plansMatchingFilters(loadedPlans, planListFilters)
  const filteredPlansMatchingSearch = plansMatchingSearchText(filteredPlans, searchText)
  const visiblePlans = sortedPlans(filteredPlansMatchingSearch, planSort)
  const planYearGroups = groupPlansByShootYear(visiblePlans, planYearOrderFor(planSort))
  const archivedPlanCount = loadedPlans.filter((plan) => plan.is_archived).length
  const pastPlanCount = loadedPlans.filter((plan) => plan.is_past).length
  const hasPlans = visiblePlans.length > 0
  const isLoading = plans === null && loadErrorMessage === null
  // The blank frame has its own New Plan button. The header's button is left out
  // while it shows, so the screen does not offer the same action twice next to
  // the one in the sidebar.
  const showsEmptyState = !isLoading && !hasPlans && planView !== "calendar"
  // Says why the list is empty: no plans at all, the Filters hide them all
  // (the message then counts the hidden ones and buttons turn them back on), or
  // the filtered plans exist but none contains the search text.
  const hiddenPlanSummary = summarizeHiddenPlans(loadedPlans, planListFilters)
  let emptyStateMessage = "No plans match your search."
  if (loadedPlans.length === 0) {
    emptyStateMessage = "Pick a spot and chase the light!"
  } else if (filteredPlans.length === 0) {
    const hiddenPlansSentence = describeHiddenPlans(hiddenPlanSummary)
    emptyStateMessage = `${hiddenPlansSentence ?? "No plans match the filters."} Change the filters to see more.`
  }
  // While a search is typed, plans that match it but that the Filters hide are
  // counted and named above the results, so a search never looks complete when
  // it is not.
  const isSearching = searchText.trim() !== ""
  const hiddenSearchMatchSummary = summarizeHiddenPlans(
    isSearching ? plansMatchingSearchText(loadedPlans, searchText) : [],
    planListFilters,
  )
  const hiddenSearchMatchesSentence = describeHiddenSearchMatches(hiddenSearchMatchSummary)
  const canShowPastPlans = filteredPlans.length === 0 && hiddenPlanSummary.hiddenPastPlanCount > 0
  const canShowArchivedPlans = filteredPlans.length === 0 && hiddenPlanSummary.hiddenArchivedPlanCount > 0

  return (
    <>
      <div className={`${PAGE_CONTENT_WIDTH_CLASS_NAME} flex flex-col`}>
        <div className="flex flex-col border-b border-surface-container-high/60 pb-6 page-medium:flex-row page-medium:items-center page-medium:justify-between gap-4">
          <div className="flex items-center">
            <h1 className="text-headline-md font-semibold leading-none tracking-tight text-on-surface">Plans</h1>
            <span className="ml-3 rounded-full border border-surface-container-high bg-surface-container px-3 py-1 text-body-md font-normal text-outline">
              {isLoading ? "…" : visiblePlans.length}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <SearchInput
              searchText={searchText}
              onSearchTextChange={setSearchText}
              placeholder="Search plans…"
              ariaLabel="Search plans"
            />
            <PlanViewToggle planView={planView} onPlanViewChange={changePlanView} />
            <PlanFilterMenu
              planListFilters={planListFilters}
              planCountByStep={countPlansByStep(loadedPlans)}
              archivedPlanCount={archivedPlanCount}
              pastPlanCount={pastPlanCount}
              onSelectedPlanStepsChange={setSelectedPlanSteps}
              onShowArchivedPlansChange={setShowArchivedPlans}
              onShowPastPlansChange={setShowPastPlans}
              onShootDateRangeChange={setShootDateRange}
            />
            {showsEmptyState ? null : (
              <Button type="button" className={NEW_PLAN_BUTTON_CLASS_NAME} onClick={startNewPlan}>
                <MaterialIcon size="md" name="add" />
                <span>New Plan</span>
              </Button>
            )}
          </div>
        </div>
        {loadErrorMessage ? (
          <div className="mt-6">
            <ErrorMessage message={loadErrorMessage} onRetry={retryLoadPlans} />
          </div>
        ) : null}
        {planActions.archiveErrorMessage ? (
          <div className="mt-6">
            <ErrorMessage message={planActions.archiveErrorMessage} />
          </div>
        ) : null}
        {hiddenSearchMatchesSentence === null ? null : (
          <div role="status" className="mt-6 flex flex-wrap items-center gap-3">
            <p className="text-body-md text-on-surface-variant">{hiddenSearchMatchesSentence}</p>
            {hiddenSearchMatchSummary.hiddenPastPlanCount > 0 ? (
              <Button type="button" className={SHOW_HIDDEN_PLANS_BUTTON_CLASS_NAME} onClick={() => setShowPastPlans(true)}>
                <MaterialIcon size="md" name="history" />
                <span>Show past plans</span>
              </Button>
            ) : null}
            {hiddenSearchMatchSummary.hiddenArchivedPlanCount > 0 ? (
              <Button
                type="button"
                className={SHOW_HIDDEN_PLANS_BUTTON_CLASS_NAME}
                onClick={() => setShowArchivedPlans(true)}
              >
                <MaterialIcon size="md" name="archive" />
                <span>Show archived plans</span>
              </Button>
            ) : null}
          </div>
        )}
        {hasPlans && planView === "list" ? (
          <div className="mt-6 overflow-visible rounded-shape-md border border-surface-container-high bg-surface-container">
            <div className="flex items-center justify-between bg-surface-container-lowest/60 px-4 py-3 eyebrow-label page-medium:px-6">
              <span className={planImageColumnClassName}>
                <span className="sr-only">Photo</span>
              </span>
              <span className="flex min-w-0 flex-1 items-center gap-4 pr-4">
                <SortableHeader
                  label="Concept"
                  sortKey="subject"
                  planSort={planSort}
                  onSortClick={sortByColumn}
                />
                <span className="page-expanded:hidden">
                  <SortableHeader label="Date" sortKey="shootDate" planSort={planSort} onSortClick={sortByColumn} />
                </span>
              </span>
              <div className="flex shrink-0 items-center">
                <span className="hidden w-40 text-left page-expanded:block">
                  <SortableHeader label="Date" sortKey="shootDate" planSort={planSort} onSortClick={sortByColumn} />
                </span>
                <span className="hidden w-44 text-left page-expanded:block">Stage</span>
                <span className={planRowActionsClassName}>
                  <span className="sr-only">Actions</span>
                </span>
              </div>
            </div>
            <FadeList>
              {planYearGroups.map((planYearGroup) => {
                const yearIsCollapsed = isYearCollapsed(planYearGroup.yearKey)
                return (
                  <FadeListItem key={planYearGroup.yearKey} element="div" fadeSeconds={PLAN_FADE_DURATION_SECONDS}>
                    <PlanYearHeader
                      variant="listRow"
                      yearLabel={planYearGroup.yearLabel}
                      planCount={planYearGroup.plans.length}
                      isCollapsed={yearIsCollapsed}
                      onToggleCollapsed={() => toggleYearCollapsed(planYearGroup.yearKey)}
                    />
                    <Collapsible isOpen={!yearIsCollapsed}>
                      <ProgressiveRows
                        rows={planYearGroup.plans}
                        renderRow={(plan, planIndex) => (
                          <FadeListItem key={plan.plan_id} element="div" fadeSeconds={PLAN_FADE_DURATION_SECONDS}>
                            <PlanListRow {...planRowPropsFor(plan, planIndex)} />
                          </FadeListItem>
                        )}
                      />
                    </Collapsible>
                  </FadeListItem>
                )
              })}
            </FadeList>
          </div>
        ) : null}
        {hasPlans && planView === "cards" ? (
          <div className="mt-6 flex flex-col">
            <FadeList>
              {planYearGroups.map((planYearGroup) => {
                const yearIsCollapsed = isYearCollapsed(planYearGroup.yearKey)
                return (
                  <FadeListItem
                    key={planYearGroup.yearKey}
                    element="div"
                    fadeSeconds={PLAN_FADE_DURATION_SECONDS}
                    className="pb-6"
                  >
                    <PlanYearHeader
                      variant="cardSection"
                      yearLabel={planYearGroup.yearLabel}
                      planCount={planYearGroup.plans.length}
                      isCollapsed={yearIsCollapsed}
                      onToggleCollapsed={() => toggleYearCollapsed(planYearGroup.yearKey)}
                    />
                    <Collapsible isOpen={!yearIsCollapsed}>
                      <div className="layout-grid mt-3 *:col-span-4 page-large:*:col-span-3">
                        <ProgressiveRows
                          rows={planYearGroup.plans}
                          renderRow={(plan, planIndex) => (
                            <FadeListItem
                              key={plan.plan_id}
                              element="div"
                              fadeSeconds={PLAN_FADE_DURATION_SECONDS}
                              className="flex [&>*]:flex-1"
                            >
                              <PlanCard {...planRowPropsFor(plan, planIndex)} />
                            </FadeListItem>
                          )}
                        />
                      </div>
                    </Collapsible>
                  </FadeListItem>
                )
              })}
            </FadeList>
          </div>
        ) : null}
        {planView === "calendar" && !isLoading ? <PlanCalendar plans={visiblePlans} onOpenPlan={openPlan} /> : null}
        {showsEmptyState ? (
          <div className="mt-12 mb-16 flex flex-col items-center justify-center rounded-shape-lg border border-dashed border-surface-container-high bg-surface-container/50 px-4 py-20 text-center">
            <div className="mb-4">
              <BlankFrameIllustration />
            </div>
            <h2 className="text-title-lg font-medium tracking-tight text-on-surface">Blank frame</h2>
            <p className="mt-2 max-w-sm text-body-lg text-on-surface-variant">
              {emptyStateMessage}
            </p>
            <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
              {canShowPastPlans ? (
                <Button
                  type="button"
                  className={SHOW_HIDDEN_PLANS_BUTTON_CLASS_NAME}
                  onClick={() => setShowPastPlans(true)}
                >
                  <MaterialIcon size="md" name="history" />
                  <span>Show past plans</span>
                </Button>
              ) : null}
              {canShowArchivedPlans ? (
                <Button
                  type="button"
                  className={SHOW_HIDDEN_PLANS_BUTTON_CLASS_NAME}
                  onClick={() => setShowArchivedPlans(true)}
                >
                  <MaterialIcon size="md" name="archive" />
                  <span>Show archived plans</span>
                </Button>
              ) : null}
              <Button type="button" className={NEW_PLAN_BUTTON_CLASS_NAME} onClick={startNewPlan}>
                <MaterialIcon size="md" name="add" />
                <span>New Plan</span>
              </Button>
            </div>
          </div>
        ) : null}
        <PlanDeleteDialog planActions={planActions} />
        <PlanExportDialog planActions={planActions} />
      </div>
    </>
  )
}
