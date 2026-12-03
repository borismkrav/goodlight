import { useEffect, useEffectEvent, useRef, useState } from "react"
import { errorText, isRequestCancelled } from "../api/apiClient.ts"
import {
  addSessionMessage,
  createSession,
  getSession,
  listSessions,
  saveGearCard,
  startAddGearSession as requestAddGearSession,
  unarchiveGearCard,
} from "../api/sessionClient.ts"
import {
  approveLocationOption,
  approveShootScheduleProposal,
  buildLocationOptions,
  confirmShootSchedule,
  createPlan,
  createPlanSession,
  getPlan,
  rejectLocationOption,
  restoreShootScheduleLocation,
  retryLocationOptions,
} from "../api/planClient.ts"
import type { Session, SessionDetail, Plan } from "../api/types.ts"
import { notifyGearChanged } from "../gearChanges.ts"
import {
  ALL_PLAN_CONTENT_KINDS,
  CONTENT_KINDS_CHANGED_BY_SHOOT_SCHEDULE,
  notifyPlanContentChanged,
} from "../planContentChanges.ts"
import { notifyPlanListChanged } from "../planListChanges.ts"
import { readLastOpenedSessionId, readOpenSessionId, rememberOpenSession } from "./lastOpenedSession.ts"

const LOCATION_SEARCH_POLL_INTERVAL_MS = 2000

// The session shown in the session panel.
// - draft: the session New Plan opens. It exists only in this browser until the
//   first message, which creates the plan and its first session together, so a
//   draft the user leaves is gone without a trace.
// - stored: a stored session, with or without a plan. Once the session belongs to a
//   plan, its payload carries the plan, the location cards, and the schedule
//   proposals. A session with no plan carries its gear cards.
export type OpenSession =
  | { kind: "draft" }
  | { kind: "stored"; sessionDetail: SessionDetail }

type PendingUserReply = {
  text: string
  createdAtIso: string
}

type OpenSessionOptions = {
  // The plan whose page is on screen, or null on any other screen.
  routePlanId: string | null
  // Called with the plan every time a plan session comes back, so the plan on
  // screen shows the same state as the session.
  onPlanShown: (plan: Plan) => void
  // Called when the rail's list may have changed: a session was created,
  // answered (its cost or Claude's title changed), or moved to a plan.
  onSessionListChanged: () => void
}

function storedSession(sessionDetail: SessionDetail): OpenSession {
  return { kind: "stored", sessionDetail }
}

function sessionIdOf(openSession: OpenSession | null): string | null {
  if (openSession === null || openSession.kind === "draft") {
    return null
  }
  return openSession.sessionDetail.session.session_id
}

export function planIdOfOpenSession(openSession: OpenSession | null): string | null {
  if (openSession === null || openSession.kind === "draft") {
    return null
  }
  return openSession.sessionDetail.plan?.plan_id ?? null
}

// Puts a changed session row into the plan's list of sessions, so a renamed or
// archived session shows its new state wherever the plan lists its sessions.
function withUpdatedSessionRow(plan: Plan, updatedSession: Session): Plan {
  return {
    ...plan,
    sessions: plan.sessions.map((planSession) =>
      planSession.session_id === updatedSession.session_id
        ? { ...planSession, ...updatedSession }
        : planSession,
    ),
  }
}

// The title the server gives a session that has not been named yet (`NEW_SESSION_NAME` in
// `plan_service.py`). A session still called this, with no turns, is unused.
const NEW_SESSION_NAME = "New Session"

// The plan fields the plans list and the left nav show. When one of them
// changes, those lists load again.
function listedPlanFieldsOf(plan: Plan): string {
  return [plan.plan_name, plan.plan_status, plan.is_archived, plan.location_approved_at ?? "none"].join("|")
}

// Reads one stored session. One route serves every session, and the reply carries
// the session's plan when it has one.
async function loadSession(sessionId: string, signal?: AbortSignal): Promise<OpenSession> {
  return storedSession(await getSession(sessionId, signal))
}

// The session a plan opens into: the one last open while the plan was on screen,
// or else its newest session. Null when the plan has no session.
async function chooseSessionOfPlan(planId: string, signal: AbortSignal): Promise<Session | null> {
  const plan = await getPlan(planId, signal)
  const rememberedSessionId = readLastOpenedSessionId(planId)
  const rememberedSession = plan.sessions.find(
    (planSession) => planSession.session_id === rememberedSessionId,
  )
  // `plan.sessions` is oldest first, so the newest session is the last one.
  return rememberedSession ?? plan.sessions.at(-1) ?? null
}

// The session a screen with no plan opens into: the session that was open before the
// page loaded when it has no plan, or else the newest session that has no plan and
// is not archived (an archived session is read-only, so a message could not be
// typed in it). Null when the person has no such session. A session that belongs to a
// plan is never chosen, because a message typed in it is about that plan: asking
// it for a new shoot makes Claude propose changing the old plan.
async function chooseSessionWithoutPlan(signal: AbortSignal): Promise<OpenSession | null> {
  const rememberedOpenSessionId = readOpenSessionId()
  if (rememberedOpenSessionId !== null) {
    try {
      const rememberedSession = await loadSession(rememberedOpenSessionId, signal)
      if (planIdOfOpenSession(rememberedSession) === null) {
        return rememberedSession
      }
    } catch (error: unknown) {
      if (isRequestCancelled(error)) {
        throw error
      }
      // The remembered session is gone, so the newest session with no plan opens instead.
    }
  }
  // The server lists the sessions with no plan newest first.
  const sessionsWithoutPlan = await listSessions("general", null, "", signal)
  const newestOpenSessionWithoutPlan = sessionsWithoutPlan.find((sessionWithoutPlan) => !sessionWithoutPlan.is_archived)
  if (newestOpenSessionWithoutPlan === undefined) {
    return null
  }
  return loadSession(newestOpenSessionWithoutPlan.session_id, signal)
}

// The open session of the session panel and every button press in it. There is one
// panel for the whole app, so this hook lives above the pages and a session stays
// open while the user moves between screens. A plan session's actions use the plan
// the session belongs to, not the plan on screen, so a plan session works the same on
// every page.
//
// Which session opens:
// - When a plan's page opens, that plan's last opened session, unless a session of
//   that plan is already open.
// - When a screen with no plan opens (the first screen after a page load, or
//   leaving a plan's page), a session that has no plan: the one open before the
//   reload, or else the newest. A plan's session stays on its own plan's page, so
//   a message typed on the Plans page cannot change a plan by accident. A New
//   Plan draft or a session with no plan that is already open stays open.
export function useOpenSession({ routePlanId, onPlanShown, onSessionListChanged }: OpenSessionOptions) {
  const [openSession, setOpenSession] = useState<OpenSession | null>(null)
  const [isOpeningSession, setIsOpeningSession] = useState(true)
  const [sessionLoadErrorMessage, setSessionLoadErrorMessage] = useState<string | null>(null)
  const [isSending, setIsSending] = useState(false)
  const [pendingUserReply, setPendingUserReply] = useState<PendingUserReply | null>(null)
  // The plan whose Scout Locations request is running, so its canvas shows the search at once.
  const [scoutingPlanId, setScoutingPlanId] = useState<string | null>(null)
  // The session the location search was started in, while the request runs. That
  // session shows the location cards even before its stored intro message exists.
  const [locationSearchSessionId, setLocationSearchSessionId] = useState<string | null>(null)
  // The proposed schedule version whose Approve request is running, so only its button says "Approving…".
  const [approvingProposedShootScheduleId, setApprovingProposedShootScheduleId] = useState<string | null>(null)
  // The gear card whose Save or Unarchive request is running, or null.
  const [pressingGearProposalId, setPressingGearProposalId] = useState<string | null>(null)
  const [replyErrorMessage, setReplyErrorMessage] = useState<string | null>(null)
  const [replacingLocationOptionId, setReplacingLocationOptionId] = useState<string | null>(null)
  const [isCreatingSession, setIsCreatingSession] = useState(false)
  const [createSessionErrorMessage, setCreateSessionErrorMessage] = useState<string | null>(null)
  // Every session the panel has loaded, by session id, so opening one again shows it
  // at once while a fresh copy is read.
  const cachedSessions = useRef(new Map<string, OpenSession>())
  // The request that is loading a session to open. A newer choice or a button
  // press aborts it, so an old answer cannot replace newer data.
  const loadAbortController = useRef<AbortController | null>(null)
  // The listed fields of each plan seen so far, to tell when the plans list must reload.
  const listedPlanFieldsById = useRef(new Map<string, string>())
  // The plan on screen the last time a session was chosen for the screen, or
  // undefined before the first choice. React runs a mount effect twice in
  // development, and this makes the second run choose nothing.
  const lastChosenScreenPlanId = useRef<string | null | undefined>(undefined)

  const openSessionId = sessionIdOf(openSession)
  const openSessionDetail = openSession?.kind === "stored" ? openSession.sessionDetail : null
  const isOpenPlanSearching = openSessionDetail?.plan?.location_search_in_progress === true

  // Aborts the running session load and returns a controller for a new one.
  function startSessionLoad(): AbortController {
    loadAbortController.current?.abort()
    const abortController = new AbortController()
    loadAbortController.current = abortController
    return abortController
  }

  // Tells the plans list and the left nav to load again when a plan they show changed.
  function notifyIfListedPlanChanged(plan: Plan) {
    const listedFields = listedPlanFieldsOf(plan)
    const previousListedFields = listedPlanFieldsById.current.get(plan.plan_id)
    listedPlanFieldsById.current.set(plan.plan_id, listedFields)
    if (previousListedFields !== undefined && previousListedFields !== listedFields) {
      notifyPlanListChanged()
    }
  }

  // Shows a freshly read session, keeps a copy for the next time it is opened,
  // and passes its plan on to the plan on screen.
  function showSession(session: OpenSession) {
    const sessionId = sessionIdOf(session)
    if (sessionId !== null) {
      cachedSessions.current.set(sessionId, session)
    }
    setOpenSession(session)
    setSessionLoadErrorMessage(null)
    const sessionPlan = session.kind === "stored" ? session.sessionDetail.plan : null
    if (sessionPlan !== null) {
      notifyIfListedPlanChanged(sessionPlan)
      onPlanShown(sessionPlan)
    }
  }

  // Shows a session and remembers it as the open session.
  function showAndRememberSession(session: OpenSession) {
    showSession(session)
    const sessionId = sessionIdOf(session)
    if (sessionId !== null) {
      rememberOpenSession({ sessionId, planId: planIdOfOpenSession(session) })
    }
  }

  function reportSessionLoadError(error: unknown) {
    if (isRequestCancelled(error)) {
      return
    }
    setSessionLoadErrorMessage(errorText(error, "The session could not be opened."))
  }

  // Opens one stored session. A session opened before shows from the cache at once
  // and is refreshed in the background. Only a session never opened waits for the server.
  async function openSessionById(sessionId: string) {
    if (sessionId === openSessionId) {
      return
    }
    const abortController = startSessionLoad()
    setReplyErrorMessage(null)
    setSessionLoadErrorMessage(null)
    const cachedSession = cachedSessions.current.get(sessionId)
    if (cachedSession !== undefined) {
      showAndRememberSession(cachedSession)
    } else {
      setIsOpeningSession(true)
    }
    try {
      const freshSession = await loadSession(sessionId, abortController.signal)
      if (abortController.signal.aborted) {
        return
      }
      if (cachedSession === undefined || JSON.stringify(cachedSession) !== JSON.stringify(freshSession)) {
        showAndRememberSession(freshSession)
      }
    } catch (error: unknown) {
      if (cachedSession === undefined) {
        reportSessionLoadError(error)
      }
    } finally {
      if (!abortController.signal.aborted) {
        setIsOpeningSession(false)
      }
    }
  }

  // Opens the session a plan's page starts with, unless a session of that plan is
  // already open.
  async function openSessionOfPlan(planId: string) {
    if (planIdOfOpenSession(openSession) === planId) {
      return
    }
    const abortController = startSessionLoad()
    setIsOpeningSession(true)
    try {
      const chosenSession = await chooseSessionOfPlan(planId, abortController.signal)
      if (chosenSession === null) {
        setOpenSession(null)
        return
      }
      showAndRememberSession(await loadSession(chosenSession.session_id, abortController.signal))
    } catch (error: unknown) {
      reportSessionLoadError(error)
    } finally {
      if (!abortController.signal.aborted) {
        setIsOpeningSession(false)
      }
    }
  }

  // Opens a session with no plan, for a screen that is not a plan's page. With no
  // session to open, the panel says no session is open and the New button starts one.
  async function openSessionWithoutPlan() {
    const abortController = startSessionLoad()
    setIsOpeningSession(true)
    try {
      const chosenSession = await chooseSessionWithoutPlan(abortController.signal)
      if (chosenSession === null) {
        setOpenSession(null)
        return
      }
      showAndRememberSession(chosenSession)
    } catch (error: unknown) {
      reportSessionLoadError(error)
    } finally {
      if (!abortController.signal.aborted) {
        setIsOpeningSession(false)
      }
    }
  }

  // Runs when the plan on screen changes. It reads the newest open session, so
  // it is an effect event and not part of the effect's dependencies. On a
  // screen with no plan, a session with no plan or a draft that is already open
  // stays; any other state (nothing open, or a plan's session) opens a session with
  // no plan.
  const chooseSessionForScreen = useEffectEvent((screenPlanId: string | null) => {
    if (lastChosenScreenPlanId.current === screenPlanId) {
      return
    }
    lastChosenScreenPlanId.current = screenPlanId
    if (screenPlanId !== null) {
      void openSessionOfPlan(screenPlanId)
      return
    }
    const isOpenSessionWithoutPlan = openSession !== null && planIdOfOpenSession(openSession) === null
    if (isOpenSessionWithoutPlan) {
      return
    }
    void openSessionWithoutPlan()
  })

  // The effect has no cleanup that aborts the load: React runs a mount effect
  // twice in development, and the second run would otherwise cancel the first
  // session without starting another. A newer load aborts an older one instead.
  useEffect(() => {
    chooseSessionForScreen(routePlanId)
  }, [routePlanId])

  // A poll's answer is shown with the newest `showSession`, which is why it is an
  // effect event and not a dependency of the polling effect.
  const showPolledSession = useEffectEvent((polledSession: OpenSession) => {
    showSession(polledSession)
  })

  // While the open session's plan searches for locations, read the session again
  // every few seconds so the cards appear as they are stored. Polling pauses
  // while a button press runs, so an old poll cannot overwrite its newer result.
  useEffect(() => {
    if (openSessionDetail === null || !isOpenPlanSearching || isSending) {
      return
    }
    const polledSessionId = openSessionDetail.session.session_id
    const abortController = new AbortController()
    const pollTimer = window.setTimeout(() => {
      getSession(polledSessionId, abortController.signal)
        .then((polledSessionDetail) => {
          showPolledSession(storedSession(polledSessionDetail))
        })
        .catch(() => {
          // A failed poll is not shown. The next state change polls again.
        })
    }, LOCATION_SEARCH_POLL_INTERVAL_MS)
    return () => {
      abortController.abort()
      window.clearTimeout(pollTimer)
    }
  }, [openSessionDetail, isOpenPlanSearching, isSending])

  // Opens the New Plan draft. Any session load still running is dropped.
  function startDraftPlanSession() {
    loadAbortController.current?.abort()
    setIsOpeningSession(false)
    setSessionLoadErrorMessage(null)
    setReplyErrorMessage(null)
    setOpenSession({ kind: "draft" })
  }

  // Creates a session with `createSessionRequest`, then opens it and lists it in the
  // rail. A second press while one session is being created does nothing.
  async function createAndOpenSession(createSessionRequest: () => Promise<Session>) {
    if (isCreatingSession) {
      return
    }
    const abortController = startSessionLoad()
    setIsCreatingSession(true)
    setCreateSessionErrorMessage(null)
    try {
      const createdSession = await createSessionRequest()
      showAndRememberSession(await loadSession(createdSession.session_id, abortController.signal))
      onSessionListChanged()
    } catch (error: unknown) {
      if (!isRequestCancelled(error)) {
        setCreateSessionErrorMessage(errorText(error, "The session could not be created."))
      }
    } finally {
      setIsCreatingSession(false)
    }
  }

  // True when the open session is a new session nobody has written in: still called
  // "New Session", no turns, and in the place a New press would create one (the plan
  // on screen, or no plan). Pressing New again would only leave a second empty
  // session in the rail, so the press keeps this one.
  function isOpenSessionAnUnusedNewSession(): boolean {
    if (openSessionDetail === null) {
      return false
    }
    const isUnused = openSessionDetail.session.session_name === NEW_SESSION_NAME && openSessionDetail.messages.length === 0
    const isInTheScopeOfNew = (openSessionDetail.plan?.plan_id ?? null) === routePlanId
    return isUnused && isInTheScopeOfNew
  }

  // Runs the rail's New button. On a plan's page the new session belongs to that
  // plan. On any other page it has no plan. An unused New Session that is already
  // open is not replaced by another empty one.
  function startNewSession() {
    if (isOpenSessionAnUnusedNewSession()) {
      return
    }
    void createAndOpenSession(() => (routePlanId !== null ? createPlanSession(routePlanId) : createSession()))
  }

  // Runs the Gear page's Add Item button: a session with no plan that already asks
  // which gear the person wants to add.
  function startAddGearSession() {
    void createAndOpenSession(requestAddGearSession)
  }

  // Runs one button press that returns a session: marks the panel busy, shows the
  // new session or the error, and always clears the busy state. `cleanup` runs
  // last, for state that only lives while the call runs. Returns whether the
  // call succeeded.
  async function runSessionAction({
    call,
    fallbackMessage,
    cleanup,
  }: {
    call: () => Promise<OpenSession>
    fallbackMessage: string
    cleanup?: () => void
  }): Promise<boolean> {
    loadAbortController.current?.abort()
    setIsSending(true)
    setReplyErrorMessage(null)
    try {
      showAndRememberSession(await call())
      return true
    } catch (error: unknown) {
      setReplyErrorMessage(errorText(error, fallbackMessage))
      return false
    } finally {
      cleanup?.()
      setIsSending(false)
    }
  }

  // Runs a press on the open plan session, with that session's own plan.
  function runPlanSessionAction({
    call,
    fallbackMessage,
    cleanup,
  }: {
    call: (planId: string, sessionId: string) => Promise<SessionDetail>
    fallbackMessage: string
    cleanup?: () => void
  }): Promise<boolean> {
    const openSessionPlan = openSessionDetail?.plan ?? null
    if (openSessionDetail === null || openSessionPlan === null) {
      return Promise.resolve(false)
    }
    const planId = openSessionPlan.plan_id
    const sessionId = openSessionDetail.session.session_id
    return runSessionAction({
      call: async () => storedSession(await call(planId, sessionId)),
      fallbackMessage,
      cleanup,
    })
  }

  // The first message of the New Plan draft creates the plan and its first
  // session together, and the session then belongs to the new plan.
  async function createPlanFromDraft(message: string): Promise<OpenSession> {
    const createdSessionDetail = await createPlan(message)
    notifyPlanListChanged()
    return storedSession(createdSessionDetail)
  }

  // Sends a message to a stored session, with or without a plan. A message in a
  // session with no plan may make Claude start one. The reply then already
  // carries the plan, so the schedule confirmation card shows at once, and the
  // plans list loads again to show the new plan.
  async function sendStoredSessionMessage(sessionDetail: SessionDetail, message: string): Promise<OpenSession> {
    const answeredSessionDetail = await addSessionMessage(sessionDetail.session.session_id, message)
    const planWasStarted = sessionDetail.plan === null && answeredSessionDetail.plan !== null
    if (planWasStarted) {
      notifyPlanListChanged()
    }
    // Claude's tools may have changed the plan's kit, shots, or any other rows.
    if (answeredSessionDetail.plan !== null) {
      notifyPlanContentChanged({
        planId: answeredSessionDetail.plan.plan_id,
        changedContentKinds: ALL_PLAN_CONTENT_KINDS,
      })
    }
    return storedSession(answeredSessionDetail)
  }

  // Starts a new plan from a request the person already wrote, such as the
  // request of a plan that failed. A failed plan takes no new message, so this
  // is its way forward: the same words go to the New Plan draft as its first
  // message, which creates the plan and opens its session.
  function startPlanFromRequest(userRequest: string) {
    startDraftPlanSession()
    setPendingUserReply({ text: userRequest, createdAtIso: new Date().toISOString() })
    void runSessionAction({
      call: () => createPlanFromDraft(userRequest),
      fallbackMessage: "The plan could not be created.",
      cleanup: () => setPendingUserReply(null),
    }).then((wasSent) => {
      if (wasSent) {
        onSessionListChanged()
      }
    })
  }

  async function sendReply(message: string): Promise<boolean> {
    if (openSession === null) {
      return false
    }
    setPendingUserReply({ text: message, createdAtIso: new Date().toISOString() })
    const sessionAtSend = openSession
    const wasSent = await runSessionAction({
      call: () => {
        if (sessionAtSend.kind === "draft") {
          return createPlanFromDraft(message)
        }
        return sendStoredSessionMessage(sessionAtSend.sessionDetail, message)
      },
      fallbackMessage: sessionAtSend.kind === "draft" ? "The plan could not be created." : "The reply could not be sent.",
      cleanup: () => setPendingUserReply(null),
    })
    if (wasSent) {
      onSessionListChanged()
    }
    return wasSent
  }

  // Opens a new session on the plan, with `sessionName` as its title, and sends it
  // `message` as the person's first words. A plan's tabs use this for their
  // "Ask Claude" buttons, such as "Suggest gear", so the person does not have
  // to find the session and type the request. A new session is used, and not the
  // open one, because the open session may belong to another plan or be mid-task.
  function askClaudeInNewPlanSession(planId: string, sessionName: string, message: string) {
    setPendingUserReply({ text: message, createdAtIso: new Date().toISOString() })
    void runSessionAction({
      call: async () => {
        const createdSession = await createPlanSession(planId, sessionName)
        const openedSession = await loadSession(createdSession.session_id)
        showAndRememberSession(openedSession)
        onSessionListChanged()
        const answeredSessionDetail = await addSessionMessage(createdSession.session_id, message)
        notifyPlanContentChanged({ planId, changedContentKinds: ALL_PLAN_CONTENT_KINDS })
        return storedSession(answeredSessionDetail)
      },
      fallbackMessage: "The request could not be sent.",
      cleanup: () => setPendingUserReply(null),
    })
  }

  // Confirming only records the schedule and moves the plan to `location_scouting`.
  function confirmSchedule() {
    void runPlanSessionAction({
      call: confirmShootSchedule,
      fallbackMessage: "The shoot schedule could not be confirmed.",
    })
  }

  // Opens a new "Scout Locations" session on the plan and builds the location cards
  // in it. The session is created by a quick call of its own, so the panel can
  // switch to it and show placeholder cards while the slow search runs. Each
  // press opens another session. If the build fails, the plan stays as it was and
  // the same button runs the build again. `userRequest` is the user's words
  // from the session's "Scout in a new session" button, so the new cards match what
  // they asked for. The plan page's buttons send none.
  function scoutLocations(planId: string, userRequest?: string) {
    setScoutingPlanId(planId)
    void runSessionAction({
      call: async () => {
        const scoutSession = await createPlanSession(planId, "Scout Locations")
        const openedScoutSession = await loadSession(scoutSession.session_id)
        showAndRememberSession(openedScoutSession)
        setLocationSearchSessionId(scoutSession.session_id)
        onSessionListChanged()
        return storedSession(await buildLocationOptions(planId, scoutSession.session_id, userRequest))
      },
      fallbackMessage: "The location search could not be started.",
      cleanup: () => {
        setScoutingPlanId(null)
        setLocationSearchSessionId(null)
      },
    })
  }

  // Makes the schedule version Claude proposed the plan's confirmed schedule.
  // The new window can clear the time of shots that are now outside it, so the
  // plan's rows are loaded again once it is approved.
  function approveScheduleProposal(proposedShootScheduleId: string) {
    setApprovingProposedShootScheduleId(proposedShootScheduleId)
    void runPlanSessionAction({
      call: async (planId, sessionId) => {
        const approvedSessionDetail = await approveShootScheduleProposal(planId, sessionId, proposedShootScheduleId)
        notifyPlanContentChanged({ planId, changedContentKinds: CONTENT_KINDS_CHANGED_BY_SHOOT_SCHEDULE })
        return approvedSessionDetail
      },
      fallbackMessage: "The schedule change could not be approved.",
      cleanup: () => setApprovingProposedShootScheduleId(null),
    })
  }

  // Runs a press on a gear card of the open session. Only that card shows as busy
  // while the call runs. A success changes the person's gear, so the Gear page
  // and the left nav's count load it again.
  function runGearCardAction({
    gearProposalId,
    call,
    fallbackMessage,
  }: {
    gearProposalId: string
    call: (sessionId: string) => Promise<SessionDetail>
    fallbackMessage: string
  }) {
    if (openSessionDetail === null) {
      return
    }
    const sessionId = openSessionDetail.session.session_id
    setPressingGearProposalId(gearProposalId)
    void runSessionAction({
      call: async () => storedSession(await call(sessionId)),
      fallbackMessage,
      cleanup: () => setPressingGearProposalId(null),
    }).then((wasChanged) => {
      if (wasChanged) {
        notifyGearChanged()
      }
    })
  }

  // Adds the item of a gear card to the person's gear with the count they set
  // on the card. Gear cards are only in sessions with no plan.
  function saveGearProposal(gearProposalId: string, quantity: number) {
    runGearCardAction({
      gearProposalId,
      call: (sessionId) => saveGearCard(sessionId, gearProposalId, quantity),
      fallbackMessage: "The gear could not be saved.",
    })
  }

  // Brings back an item the person archived, from the card Claude showed when
  // they mentioned it again.
  function unarchiveGearProposal(gearProposalId: string) {
    runGearCardAction({
      gearProposalId,
      call: (sessionId) => unarchiveGearCard(sessionId, gearProposalId),
      fallbackMessage: "The gear could not be unarchived.",
    })
  }

  // Brings an earlier schedule and its location back as the current ones. The
  // server writes a turn about it into a session of the plan: the open session when
  // it belongs to the plan, or else the plan's last opened session, which then opens.
  function restoreVersion(plan: Plan, shootScheduleLocationId: string) {
    const rememberedSessionId = readLastOpenedSessionId(plan.plan_id)
    const openSessionOfThisPlan = planIdOfOpenSession(openSession) === plan.plan_id ? openSessionId : null
    const fallbackSession =
      plan.sessions.find((planSession) => planSession.session_id === rememberedSessionId) ??
      plan.sessions.at(-1)
    const restoreSessionId = openSessionOfThisPlan ?? fallbackSession?.session_id
    if (restoreSessionId === undefined) {
      return
    }
    void runSessionAction({
      call: async () => {
        const restoredSessionDetail = await restoreShootScheduleLocation(
          plan.plan_id,
          restoreSessionId,
          shootScheduleLocationId,
        )
        // The restored schedule has its own window, which can clear shot times.
        notifyPlanContentChanged({
          planId: plan.plan_id,
          changedContentKinds: CONTENT_KINDS_CHANGED_BY_SHOOT_SCHEDULE,
        })
        return storedSession(restoredSessionDetail)
      },
      fallbackMessage: "That version could not be restored.",
    })
  }

  function approveLocation(locationOptionId: string) {
    void runPlanSessionAction({
      call: (planId, sessionId) => approveLocationOption(planId, sessionId, locationOptionId),
      fallbackMessage: "The location could not be approved.",
    })
  }

  function rejectLocation(locationOptionId: string) {
    setReplacingLocationOptionId(locationOptionId)
    void runPlanSessionAction({
      call: (planId, sessionId) => rejectLocationOption(planId, sessionId, locationOptionId),
      fallbackMessage: "The location could not be rejected.",
      cleanup: () => setReplacingLocationOptionId(null),
    })
  }

  function retryLocations() {
    void runPlanSessionAction({
      call: retryLocationOptions,
      fallbackMessage: "The location search could not be retried.",
    })
  }

  // Puts a plan changed outside the panel (a new name, photo mode, or archive
  // flag) into the open session and the cached sessions of that plan.
  function showUpdatedPlan(updatedPlan: Plan) {
    listedPlanFieldsById.current.set(updatedPlan.plan_id, listedPlanFieldsOf(updatedPlan))
    for (const [cachedSessionId, cachedSession] of cachedSessions.current) {
      if (cachedSession.kind === "stored" && cachedSession.sessionDetail.plan?.plan_id === updatedPlan.plan_id) {
        cachedSessions.current.set(cachedSessionId, storedSession({ ...cachedSession.sessionDetail, plan: updatedPlan }))
      }
    }
    setOpenSession((currentSession) => {
      if (currentSession?.kind !== "stored" || currentSession.sessionDetail.plan?.plan_id !== updatedPlan.plan_id) {
        return currentSession
      }
      return storedSession({ ...currentSession.sessionDetail, plan: updatedPlan })
    })
  }

  // Reads one session again after the server added turns to it outside the session's
  // own send, such as a location the person picked on the Overview while the
  // schedule is still collected. The session shows the new turns when it is the
  // open one. Any other session only loses its cached copy, so it loads fresh the
  // next time it opens.
  async function reloadSession(sessionId: string) {
    cachedSessions.current.delete(sessionId)
    if (sessionId !== openSessionId) {
      return
    }
    try {
      showSession(await loadSession(sessionId))
    } catch (error: unknown) {
      reportSessionLoadError(error)
    }
  }

  // Closes the open session when its plan was deleted, and forgets that plan's sessions.
  function forgetPlan(deletedPlanId: string) {
    for (const [cachedSessionId, cachedSession] of cachedSessions.current) {
      if (planIdOfOpenSession(cachedSession) === deletedPlanId) {
        cachedSessions.current.delete(cachedSessionId)
      }
    }
    setOpenSession((currentSession) => (planIdOfOpenSession(currentSession) === deletedPlanId ? null : currentSession))
  }

  // Puts a changed session row (a new title or archive flag) into the open session:
  // into its own row when it is the changed session, and into its plan's list of
  // sessions when it belongs to a plan.
  function showUpdatedSession(updatedSession: Session) {
    cachedSessions.current.delete(updatedSession.session_id)
    setOpenSession((currentSession) => {
      if (currentSession === null || currentSession.kind === "draft") {
        return currentSession
      }
      const { sessionDetail } = currentSession
      const isUpdatedSessionOpen = sessionDetail.session.session_id === updatedSession.session_id
      if (!isUpdatedSessionOpen && sessionDetail.plan === null) {
        return currentSession
      }
      const shownSession = isUpdatedSessionOpen
        ? { ...sessionDetail.session, ...updatedSession }
        : sessionDetail.session
      const openPlan =
        sessionDetail.plan === null ? null : withUpdatedSessionRow(sessionDetail.plan, updatedSession)
      return storedSession({ ...sessionDetail, session: shownSession, plan: openPlan })
    })
  }

  return {
    openSession,
    openSessionId,
    isOpeningSession,
    sessionLoadErrorMessage,
    isSending,
    pendingUserReply,
    scoutingPlanId,
    locationSearchSessionId,
    approvingProposedShootScheduleId,
    pressingGearProposalId,
    replyErrorMessage,
    replacingLocationOptionId,
    isCreatingSession,
    createSessionErrorMessage,
    openSessionById,
    startDraftPlanSession,
    startPlanFromRequest,
    startNewSession,
    startAddGearSession,
    sendReply,
    confirmSchedule,
    scoutLocations,
    askClaudeInNewPlanSession,
    approveScheduleProposal,
    saveGearProposal,
    unarchiveGearProposal,
    restoreVersion,
    approveLocation,
    rejectLocation,
    retryLocations,
    showUpdatedPlan,
    reloadSession,
    forgetPlan,
    showUpdatedSession,
  }
}

export type OpenSessionControls = ReturnType<typeof useOpenSession>
