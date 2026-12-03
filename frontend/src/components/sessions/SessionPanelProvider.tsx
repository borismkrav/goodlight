import { useEffect, useState, type ReactNode } from "react"
import { useMatch } from "react-router-dom"
import type { Session, SessionListFilter, Plan } from "../../api/types.ts"
import { useSessionList } from "../../hooks/useSessionList.ts"
import { planIdOfOpenSession, useOpenSession } from "../../hooks/useOpenSession.ts"
import { usePersistedDrawerExpanded } from "../../hooks/usePersistedDrawerExpanded.ts"
import { useRoutePlan } from "../../hooks/useRoutePlan.ts"
import { useShootScheduleHistory } from "../../hooks/useShootScheduleHistory.ts"
import { subscribeToPlanListChanges } from "../../planListChanges.ts"
import { SessionPanelContext, type SessionPanel, type DrawerTab } from "../../contexts/sessionPanelContext.ts"

// The rail's filter whenever the screen changes: a plan's page shows that
// plan's sessions, and any other page shows the sessions with no plan. The user can
// pick another filter after that.
function defaultSessionListFilterFor(routePlanId: string | null): SessionListFilter {
  return routePlanId === null ? "general" : "this_plan"
}

// Holds the one session panel of the app above the pages, so the open session, the
// rail's filter, and the reply being typed survive moving between screens. It
// also loads the plan on screen, which the plan canvas and the panel share, so
// a change made in the panel shows on the canvas at once.
export function SessionPanelProvider({ children }: { children: ReactNode }) {
  // The splat also matches the plan's tabs, such as `/plans/:planId/shots`, so
  // the session keeps its plan while the person moves between tabs.
  const routePlanId = useMatch("/plans/:planId/*")?.params.planId ?? null
  const [sessionListGeneration, setSessionListGeneration] = useState(0)
  const [sessionListFilter, setSessionListFilter] = useState<SessionListFilter>(defaultSessionListFilterFor(routePlanId))
  const [filterRoutePlanId, setFilterRoutePlanId] = useState(routePlanId)
  if (filterRoutePlanId !== routePlanId) {
    setFilterRoutePlanId(routePlanId)
    setSessionListFilter(defaultSessionListFilterFor(routePlanId))
  }
  const { isDrawerExpanded, setDrawerExpanded } = usePersistedDrawerExpanded()
  // Not saved: an overlay held open is part of the current task, not a layout choice.
  const [isDrawerOverlayHeldOpen, setDrawerOverlayHeldOpen] = useState(false)
  const [selectedDrawerTab, setActiveDrawerTab] = useState<DrawerTab>("sessions")
  // History belongs to a plan, so without a plan on screen only the sessions show.
  const activeDrawerTab: DrawerTab = routePlanId === null ? "sessions" : selectedDrawerTab

  function reloadSessionList() {
    setSessionListGeneration((generation) => generation + 1)
  }

  const openSession = useOpenSession({
    routePlanId,
    onPlanShown: (shownPlan) => routePlan.showPlan(shownPlan),
    onSessionListChanged: reloadSessionList,
  })
  const routePlan = useRoutePlan(routePlanId, {
    shouldPollDuringLocationSearch: planIdOfOpenSession(openSession.openSession) !== routePlanId,
  })
  const sessionList = useSessionList({ sessionListFilter, routePlanId, refreshKey: sessionListGeneration })
  const plan = routePlan.plan
  // The history changes whenever the plan moves to another version or stage,
  // so this key makes the list load again at those moments.
  const scheduleHistory = useShootScheduleHistory(
    routePlanId,
    [
      plan?.shoot_schedule_location_id ?? "none",
      plan?.plan_status ?? "none",
      plan?.shoot_schedule_status ?? "none",
      plan?.location_approved_at ?? "none",
    ].join(":"),
  )

  // A plan renamed, archived, or deleted from the left nav or the plans page
  // changes the plan names and sessions the rail shows.
  useEffect(() => {
    return subscribeToPlanListChanges(() => {
      setSessionListGeneration((generation) => generation + 1)
    })
  }, [])

  // A button that opens the session keeps the user's layout choice. It always asks
  // for the overlay to be held open, and the drawer decides whether it needs
  // one: a panel pinned beside the page ignores the request, while a collapsed
  // panel, or one the window is too narrow to pin, opens as an overlay, so the
  // page does not move and the session stays up after the pointer leaves it, until
  // a click outside it. The saved "expanded" choice alone cannot decide this,
  // because a narrow window shows an "expanded" panel collapsed.
  function showSessionsTab() {
    setActiveDrawerTab("sessions")
    setDrawerOverlayHeldOpen(true)
  }

  const sessionPanel: SessionPanel = {
    routePlanId,
    routePlan,
    openSession,
    sessionList,
    sessionListFilter,
    selectSessionListFilter: setSessionListFilter,
    isDrawerExpanded,
    setDrawerExpanded,
    isDrawerOverlayHeldOpen,
    setDrawerOverlayHeldOpen,
    activeDrawerTab,
    setActiveDrawerTab,
    showSessionsTab,
    scheduleHistory,
    startNewPlan: () => {
      showSessionsTab()
      openSession.startDraftPlanSession()
    },
    startPlanFromRequest: (userRequest: string) => {
      showSessionsTab()
      openSession.startPlanFromRequest(userRequest)
    },
    startAddingGear: () => {
      showSessionsTab()
      openSession.startAddGearSession()
    },
    scoutLocations: (planId: string) => {
      showSessionsTab()
      openSession.scoutLocations(planId)
    },
    showUpdatedPlan: (updatedPlan: Plan) => {
      routePlan.showPlan(updatedPlan)
      openSession.showUpdatedPlan(updatedPlan)
      reloadSessionList()
    },
    reloadSession: openSession.reloadSession,
    forgetPlan: (deletedPlanId: string) => {
      openSession.forgetPlan(deletedPlanId)
      reloadSessionList()
    },
    showUpdatedSession: (updatedSession: Session) => {
      sessionList.showUpdatedSession(updatedSession)
      openSession.showUpdatedSession(updatedSession)
    },
  }

  return <SessionPanelContext.Provider value={sessionPanel}>{children}</SessionPanelContext.Provider>
}
