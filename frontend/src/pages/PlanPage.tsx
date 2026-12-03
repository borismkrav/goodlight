import { useState } from "react"
import { Link, Navigate, useLocation, useNavigate, useOutlet, useParams } from "react-router-dom"
import { errorText } from "../api/apiClient.ts"
import { imageFileProblemOf } from "../api/imageUploadLimits.ts"
import { setPlanPhotoDisplayMode, uploadPlanCustomImage } from "../api/planClient.ts"
import type { PhotoDisplayMode, Plan } from "../api/types.ts"
import { useSessionPanel } from "../contexts/sessionPanelContext.ts"
import { ErrorMessage } from "../components/ErrorMessage.tsx"
import { MaterialIcon } from "../components/MaterialIcon.tsx"
import { PAGE_CONTENT_WIDTH_CLASS_NAME } from "../components/pageWidth.ts"
import { FadingScreen } from "../components/PageTransition.tsx"
import { RouteErrorBoundary } from "../components/ScreenErrorBoundary.tsx"
import { PlanCanvas } from "../components/PlanCanvas.tsx"
import { isPlanGreyedOut } from "../components/plans/planStatusLabels.ts"
import type { PlanSectionContext } from "../components/plans/planSectionContext.ts"
import { SlowLoadingMessage } from "../components/SlowLoadingMessage.tsx"
import { usePlanTitleEditor } from "../components/PlanTitle.tsx"
import { PlanDeleteDialog } from "../components/plans/PlanDeleteDialog.tsx"
import { PlanExportDialog } from "../components/plans/PlanExportDialog.tsx"
import { PlanHoverActions } from "../components/plans/PlanHoverActions.tsx"
import { usePlanActions } from "../hooks/usePlanActions.ts"

// Sends an address that names no tab, such as `/plans/abc/typo`, to the plan's
// Overview instead of showing a tab bar over an empty page.
export function PlanSectionRedirect() {
  const { planId } = useParams()
  return <Navigate to={`/plans/${planId}`} replace />
}

// The layout of a plan's address and of every tab under it (`/plans/:planId`,
// `/plans/:planId/shots`, and so on). It loads the plan once and draws the title
// and the tab bar, then the open tab in an `Outlet`.
export function PlanPage() {
  const { planId } = useParams()
  if (!planId) {
    return <ErrorMessage message="This page needs a plan id." />
  }
  // Keyed by plan id so opening another plan starts with fresh page state.
  return <PlanScreen key={planId} />
}

type PlanCanvasScreenProps = {
  plan: Plan
}

// The canvas of a loaded plan, at every stage, with the open tab inside it. The
// session about the plan is in the session panel beside it, which `SessionPanelProvider`
// keeps in step with this plan. The tab changes with a fade of its own, so the
// title and the tab bar stay still while the person moves between tabs.
function PlanCanvasScreen({ plan }: PlanCanvasScreenProps) {
  const { openSession, showSessionsTab, scoutLocations, showUpdatedPlan } = useSessionPanel()
  const navigate = useNavigate()
  const location = useLocation()
  const [photoDisplayModeErrorMessage, setPhotoDisplayModeErrorMessage] = useState<string | null>(null)
  const titleEditor = usePlanTitleEditor({
    planNameForId: (requestedPlanId) => (plan.plan_id === requestedPlanId ? plan.plan_name : null),
    // The panel already shows the new name everywhere, this page included.
    onPlanRenamed: () => {},
  })
  const planActions = usePlanActions({ onPlanDeleted: () => navigate("/plans") })
  const isSearchingForLocations = openSession.scoutingPlanId === plan.plan_id || plan.location_search_in_progress
  const isScoutDisabled = openSession.isSending || isPlanGreyedOut(plan)
  const planSectionContext: PlanSectionContext = {
    plan,
    isSearchingForLocations,
    isScoutDisabled,
    onScoutLocations: () => scoutLocations(plan.plan_id),
    canAskClaude: !isScoutDisabled,
    askClaude: (sessionName, message) => {
      showSessionsTab()
      openSession.askClaudeInNewPlanSession(plan.plan_id, sessionName, message)
    },
    photoDisplayModeErrorMessage,
    onChangePhotoDisplayMode: changePhotoDisplayMode,
    onUploadCustomImage: uploadCustomImage,
  }
  // The tab is captured here, and not drawn with `<Outlet>` inside the fade,
  // because the fade keeps the old tab mounted while it fades out. An `Outlet`
  // would draw the new tab inside the old one's fade.
  const openTab = useOutlet(planSectionContext)

  // The menu changes the photo at once and saves the choice on the plan. If
  // the save fails, the hero goes back to what the server has stored.
  function changePhotoDisplayMode(photoDisplayMode: PhotoDisplayMode) {
    const storedPhotoDisplayMode = plan.photo_display_mode
    if (storedPhotoDisplayMode === photoDisplayMode) {
      return
    }
    setPhotoDisplayModeErrorMessage(null)
    showUpdatedPlan({ ...plan, photo_display_mode: photoDisplayMode })
    setPlanPhotoDisplayMode(plan.plan_id, photoDisplayMode).catch((error: unknown) => {
      showUpdatedPlan({ ...plan, photo_display_mode: storedPhotoDisplayMode })
      setPhotoDisplayModeErrorMessage(errorText(error, "The photo choice could not be saved."))
    })
  }

  // Checks the file before sending it, so the person hears about a wrong type or
  // a file over 25 MB before the upload starts. The server switches the hero to
  // the new picture, and the plan it returns replaces the one on screen.
  async function uploadCustomImage(imageFile: File) {
    setPhotoDisplayModeErrorMessage(null)
    const fileProblem = imageFileProblemOf(imageFile)
    if (fileProblem !== null) {
      setPhotoDisplayModeErrorMessage(fileProblem)
      return
    }
    try {
      showUpdatedPlan(await uploadPlanCustomImage(plan.plan_id, imageFile))
    } catch (error: unknown) {
      setPhotoDisplayModeErrorMessage(errorText(error, "The image could not be uploaded."))
    }
  }

  return (
    <>
      <PlanCanvas
        plan={plan}
        titleEditor={titleEditor}
        titleHoverActions={
          <PlanHoverActions
            plan={plan}
            titleEditor={titleEditor}
            planActions={planActions}
            hiddenClassName="opacity-0 group-hover/title:opacity-100 focus-within:opacity-100"
          />
        }
      >
        <FadingScreen screenKey={location.pathname}>
          <RouteErrorBoundary placement="inside_page" message="This tab could not be shown.">
            {openTab}
          </RouteErrorBoundary>
        </FadingScreen>
      </PlanCanvas>
      {titleEditor.nameSaveError ? (
        <div className={`${PAGE_CONTENT_WIDTH_CLASS_NAME} pb-6`}>
          <ErrorMessage message={titleEditor.nameSaveError} onRetry={() => titleEditor.saveEditingPlanName()} />
        </div>
      ) : null}
      <PlanDeleteDialog planActions={planActions} />
      <PlanExportDialog planActions={planActions} />
    </>
  )
}

// The plan on screen comes from `SessionPanelProvider`, which loads it from the
// URL so the panel and this page share one copy.
function PlanScreen() {
  const { routePlan } = useSessionPanel()
  if (routePlan.loadErrorMessage) {
    // A deleted plan gets no Retry, which could never work, and a link back to
    // the plans list instead.
    return (
      <div className={`${PAGE_CONTENT_WIDTH_CLASS_NAME} flex flex-col items-start gap-4`}>
        <ErrorMessage
          message={routePlan.loadErrorMessage}
          onRetry={routePlan.isPlanMissing ? undefined : routePlan.retryLoadPlan}
        />
        {routePlan.isPlanMissing ? (
          <Link
            to="/plans"
            className="inline-flex h-control-md items-center gap-2 rounded-shape-sm border border-surface-container-high bg-surface-container-low px-4 text-label-lg text-on-surface transition-colors hover:border-primary/50"
          >
            <MaterialIcon size="md" name="arrow_back" />
            <span>Back to Plans</span>
          </Link>
        ) : null}
      </div>
    )
  }
  if (routePlan.plan === null) {
    return (
      <div className={PAGE_CONTENT_WIDTH_CLASS_NAME}>
        <p className="text-body-md text-outline">Loading plan…</p>
        <SlowLoadingMessage />
      </div>
    )
  }
  return <PlanCanvasScreen plan={routePlan.plan} />
}
