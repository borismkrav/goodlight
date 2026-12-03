import { useState } from "react"
import { usePinterestSearch } from "../../hooks/usePinterestSearch.ts"
import { useSessionArchiver } from "../../hooks/useSessionArchiver.ts"
import { useSessionNameEditor } from "../../hooks/useSessionNameEditor.ts"
import { PinterestPanel } from "../pinterest/PinterestPanel.tsx"
import { SessionDrawer } from "../SessionDrawer.tsx"
import { ShootScheduleHistory } from "../ShootScheduleHistory.tsx"
import { SessionFilterSelector } from "./SessionFilterSelector.tsx"
import { SessionRail } from "./SessionRail.tsx"
import { useSessionPanel } from "../../contexts/sessionPanelContext.ts"
import { OpenSessionView } from "./OpenSessionView.tsx"

// The one session panel beside every page: the session filter, the session rail, and the
// open session, plus the History and Pinterest tabs on a plan's page. Its state lives in
// `SessionPanelProvider`, so it is the same panel on every screen.
export function SessionPanel() {
  const {
    routePlanId,
    routePlan,
    openSession,
    sessionList,
    sessionListFilter,
    selectSessionListFilter,
    isDrawerExpanded,
    setDrawerExpanded,
    isDrawerOverlayHeldOpen,
    setDrawerOverlayHeldOpen,
    activeDrawerTab,
    setActiveDrawerTab,
    scheduleHistory,
    showUpdatedSession,
  } = useSessionPanel()
  const sessionNameEditor = useSessionNameEditor({
    sessions: sessionList.sessions ?? [],
    onSessionRenamed: showUpdatedSession,
  })
  // Called here, and not inside the Pinterest tab, so the words and the pictures stay
  // while the person switches to another tab and back.
  const pinterestSearch = usePinterestSearch()
  const sessionArchiver = useSessionArchiver({ onSessionArchived: showUpdatedSession })
  // On a phone or a tablet held upright the drawer shows the list of sessions and
  // the open session one at a time. The list is shown while this is true, and it
  // goes back to the session as soon as a session is picked or another one opens
  // (for example from New Plan), so the person never has to press back.
  const [isSessionListShownAlone, setIsSessionListShownAlone] = useState(false)
  const [lastSeenOpenSessionId, setLastSeenOpenSessionId] = useState(openSession.openSessionId)
  if (lastSeenOpenSessionId !== openSession.openSessionId) {
    setLastSeenOpenSessionId(openSession.openSessionId)
    setIsSessionListShownAlone(false)
  }
  const isDraftOpen = openSession.openSession?.kind === "draft"
  const showDraftRow = isDraftOpen && sessionListFilter !== "this_plan"
  const listedSessionCount = (sessionList.sessions ?? []).filter((session) => !session.is_archived).length
  const plan = routePlan.plan

  return (
    <SessionDrawer
      isExpanded={isDrawerExpanded}
      onSetExpanded={setDrawerExpanded}
      isOverlayHeldOpen={isDrawerOverlayHeldOpen}
      onSetOverlayHeldOpen={setDrawerOverlayHeldOpen}
      isSessionListShownAlone={isSessionListShownAlone}
      onSetSessionListShownAlone={setIsSessionListShownAlone}
      activeTab={activeDrawerTab}
      onSelectTab={setActiveDrawerTab}
      sessionCount={listedSessionCount + (showDraftRow ? 1 : 0)}
      historyCount={scheduleHistory.entries.length}
      historyView={
        routePlanId === null ? null : (
          <ShootScheduleHistory
            entries={scheduleHistory.entries}
            errorMessage={scheduleHistory.errorMessage}
            isBusy={openSession.isSending || plan === null}
            onRestore={(shootScheduleLocationId) => {
              if (plan !== null) {
                setActiveDrawerTab("sessions")
                openSession.restoreVersion(plan, shootScheduleLocationId)
              }
            }}
          />
        )
      }
      isPinterestAvailable={routePlanId !== null}
      pinterestView={routePlanId === null ? null : <PinterestPanel planId={routePlanId} search={pinterestSearch} />}
      filterSelector={
        <SessionFilterSelector
          sessionListFilter={sessionListFilter}
          routePlanName={plan?.plan_name ?? null}
          isRoutePlanOnScreen={routePlanId !== null}
          onSelectSessionListFilter={selectSessionListFilter}
        />
      }
      rail={
        <SessionRail
          sessions={sessionList.sessions}
          listErrorMessage={sessionList.listErrorMessage}
          activeSessionId={openSession.openSessionId}
          showDraftRow={showDraftRow}
          routePlan={plan}
          nameEditor={sessionNameEditor}
          archiver={sessionArchiver}
          searchText={sessionList.searchText}
          onSearchTextChange={sessionList.setSearchText}
          onSelectSession={(session) => {
            setIsSessionListShownAlone(false)
            void openSession.openSessionById(session.session_id)
          }}
          onCreateSession={() => {
            setIsSessionListShownAlone(false)
            openSession.startNewSession()
          }}
          isCreatingSession={openSession.isCreatingSession}
          createSessionErrorMessage={openSession.createSessionErrorMessage}
        />
      }
    >
      <OpenSessionView />
    </SessionDrawer>
  )
}
