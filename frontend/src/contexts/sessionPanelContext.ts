import { createContext, useContext } from "react"
import type { Session, SessionListFilter, Plan, ShootScheduleLocationEntry } from "../api/types.ts"
import type { SessionList } from "../hooks/useSessionList.ts"
import type { OpenSessionControls } from "../hooks/useOpenSession.ts"
import type { RoutePlan } from "../hooks/useRoutePlan.ts"

// The tabs of the session drawer: the list of sessions, the shoot's location history, and the
// Pinterest search. History and Pinterest belong to a plan, so they only open on a plan's page.
export type DrawerTab = "sessions" | "history" | "pinterest"

export type SessionPanel = {
  // The plan whose page is on screen, or null on any other screen.
  routePlanId: string | null
  routePlan: RoutePlan
  openSession: OpenSessionControls
  sessionList: SessionList
  sessionListFilter: SessionListFilter
  selectSessionListFilter: (sessionListFilter: SessionListFilter) => void
  // The user's saved choice to keep the panel expanded beside the page. A
  // collapsed panel leaves the page at full width.
  isDrawerExpanded: boolean
  setDrawerExpanded: (isExpanded: boolean) => void
  // Whether a collapsed panel stays open as an overlay after the pointer
  // leaves it. It turns on when the user clicks inside the overlay or a button
  // opens the session, and off when the user clicks outside the panel.
  isDrawerOverlayHeldOpen: boolean
  setDrawerOverlayHeldOpen: (isHeldOpen: boolean) => void
  activeDrawerTab: DrawerTab
  setActiveDrawerTab: (drawerTab: DrawerTab) => void
  // Shows the Sessions tab: beside the page when the panel is expanded, or as an
  // overlay that stays until a click outside it when the panel is collapsed.
  showSessionsTab: () => void
  scheduleHistory: { entries: ShootScheduleLocationEntry[]; errorMessage: string | null }
  // Opens the panel on the New Plan draft.
  startNewPlan: () => void
  // Opens the panel and creates a new plan from a request already written,
  // such as a failed plan's request.
  startPlanFromRequest: (userRequest: string) => void
  // Opens the panel on a new session that asks which gear the person wants to add.
  startAddingGear: () => void
  // Opens the panel and starts a location search in a new session of the plan.
  scoutLocations: (planId: string) => void
  // Shows a plan the page changed (a new name, photo mode, or archive flag) everywhere.
  showUpdatedPlan: (updatedPlan: Plan) => void
  // Reads a session again, for turns the server added outside the session's own send.
  reloadSession: (sessionId: string) => Promise<void>
  // Drops a deleted plan from the panel.
  forgetPlan: (deletedPlanId: string) => void
  // Shows a session row the rail changed (a new title or archive flag) everywhere.
  showUpdatedSession: (updatedSession: Session) => void
}

export const SessionPanelContext = createContext<SessionPanel | null>(null)

// The one session panel of the app. Pages use this to read the plan on screen and
// to drive the panel, for example the canvas's Scout Locations button. Only
// components inside `SessionPanelProvider` may call it.
export function useSessionPanel(): SessionPanel {
  const sessionPanel = useContext(SessionPanelContext)
  if (sessionPanel === null) {
    throw new Error("useSessionPanel must be used inside SessionPanelProvider.")
  }
  return sessionPanel
}
