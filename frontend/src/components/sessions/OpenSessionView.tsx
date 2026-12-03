import { Fragment, useState, type ReactNode } from "react"
import { planStepOf } from "../../api/planStep.ts"
import type { SessionDetail, GearProposal, Plan, PlanContentBlock, PlanMessage, TokenUsage } from "../../api/types.ts"
import { useSameDayPlans } from "../../hooks/useSameDayPlans.ts"
import type { OpenSession } from "../../hooks/useOpenSession.ts"
import { SessionCost } from "../SessionCost.tsx"
import { SessionScroller } from "../SessionScroller.tsx"
import {
  AgentStatusTurn,
  AgentThinkingTurn,
  SessionTurn,
  type ChoiceCardContext,
  type GearCardContext,
  type NewSessionScoutCardContext,
  type ProposalCardContext,
} from "../SessionTurns.tsx"
import { ErrorMessage } from "../ErrorMessage.tsx"
import { LocationOptionsPanel } from "../LocationOptionsPanel.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { ReplaceLocationDialog } from "../ReplaceLocationDialog.tsx"
import { ReplyComposer } from "../ReplyComposer.tsx"
import { ShootScheduleConfirmationCard } from "../ShootScheduleConfirmationCard.tsx"
import { useSessionPanel } from "../../contexts/sessionPanelContext.ts"
import { SessionReplyAnnouncer } from "./SessionReplyAnnouncer.tsx"
import type { LastSessionTurn } from "./sessionReplyAnnouncement.ts"
import { isSessionReadOnly } from "./sessionRules.ts"
import { GoToPlanButton } from "../GoToPlanButton.tsx"
import { PlanNextStepCallout } from "../plans/PlanNextStepCallout.tsx"
import { TruncatedText } from "../TruncatedText.tsx"

// The first turn of the New Plan draft. It is only shown, never stored: the
// plan and its session are created by the first message.
const DRAFT_OPENING_TEXT = "Tell me about your plan…"

const EMPTY_TOKEN_USAGE: TokenUsage = { input_tokens: 0, output_tokens: 0, cost_usd: "0" }

type VisibleTurn = { message: PlanMessage; text: string }

type PendingUserReply = { text: string; createdAtIso: string }

function visibleMessageText(content: PlanMessage["content"]): string | null {
  if (typeof content === "string") {
    const trimmedText = content.trim()
    return trimmedText.length > 0 ? trimmedText : null
  }
  const textParts = content.flatMap((contentBlock: PlanContentBlock) => {
    if (contentBlock.type !== "text" || typeof contentBlock.text !== "string") {
      return []
    }
    const trimmedText = contentBlock.text.trim()
    return trimmedText.length > 0 ? [trimmedText] : []
  })
  if (textParts.length === 0) {
    return null
  }
  return textParts.join("\n")
}

// The turns the session shows. A proposal, option, or new-session scout turn is drawn
// as a card, so it stays even without text.
const CARD_MESSAGE_KINDS: PlanMessage["message_kind"][] = [
  "shoot_schedule_proposal",
  "choice_options",
  "new_session_scout_offer",
]

function visibleTurnsOf(messages: PlanMessage[]): VisibleTurn[] {
  return messages.flatMap((message) => {
    if (CARD_MESSAGE_KINDS.includes(message.message_kind)) {
      return [{ message, text: "" }]
    }
    const text = visibleMessageText(message.content)
    return text ? [{ message, text }] : []
  })
}

// A turn that exists only on screen: the draft's opening line, or the user's
// reply while it is being sent.
function unsavedMessage(messageRole: PlanMessage["message_role"], text: string, createdAtIso: string): PlanMessage {
  return {
    message_id: -1,
    message_role: messageRole,
    content: text,
    input_tokens: null,
    output_tokens: null,
    agent_model_id: null,
    is_visible_to_user: true,
    message_kind: "text",
    message_payload: null,
    created_at: createdAtIso,
  }
}

type SessionTurnListProps = {
  visibleTurns: VisibleTurn[]
  pendingUserReply: PendingUserReply | null
  proposalCardContext?: ProposalCardContext
  choiceCardContext?: ChoiceCardContext
  newSessionScoutCardContext?: NewSessionScoutCardContext
  gearCardContext?: GearCardContext
  // The plan a confirmed-schedule turn offers to open. Omit it in a session with no plan.
  confirmedPlanId?: string
  // Content drawn right after the turn at `contentAfterTurnIndex`, such as the
  // location cards under the message that introduces them. Turns that come
  // later, like the user's next reply, then appear below it. Both are omitted
  // when nothing is anchored to a turn.
  contentAfterTurnIndex?: number
  contentAfterTurn?: ReactNode
}

// The stored turns, then the user's reply that is still being sent and the
// "thinking" turn that answers it.
function SessionTurnList({
  visibleTurns,
  pendingUserReply,
  proposalCardContext,
  choiceCardContext,
  newSessionScoutCardContext,
  gearCardContext,
  confirmedPlanId,
  contentAfterTurnIndex,
  contentAfterTurn,
}: SessionTurnListProps) {
  return (
    <>
      {visibleTurns.map((visibleTurn, turnIndex) => {
        // An option card or a "Scout in a new session" button is answered once any
        // user turn comes after it, so its buttons stop working and an old card
        // cannot be pressed again.
        const turnsAfterThisOne = visibleTurns.slice(turnIndex + 1)
        const isCardAnswered = turnsAfterThisOne.some((laterTurn) => laterTurn.message.message_role === "user")
        return (
          <Fragment key={`${visibleTurn.message.message_id}:${turnIndex}`}>
            <SessionTurn
              message={visibleTurn.message}
              text={visibleTurn.text}
              proposalCardContext={proposalCardContext}
              choiceCardContext={
                choiceCardContext === undefined
                  ? undefined
                  : { ...choiceCardContext, isApplyDisabled: choiceCardContext.isApplyDisabled || isCardAnswered }
              }
              newSessionScoutCardContext={
                newSessionScoutCardContext === undefined
                  ? undefined
                  : {
                      ...newSessionScoutCardContext,
                      isScoutDisabled: newSessionScoutCardContext.isScoutDisabled || isCardAnswered,
                    }
              }
              gearCardContext={gearCardContext}
              confirmedPlanId={confirmedPlanId}
            />
            {turnIndex === contentAfterTurnIndex ? contentAfterTurn : null}
          </Fragment>
        )
      })}
      {pendingUserReply ? (
        <>
          <SessionTurn
            key="pending-user-reply"
            message={unsavedMessage("user", pendingUserReply.text, pendingUserReply.createdAtIso)}
            text={pendingUserReply.text}
            proposalCardContext={proposalCardContext}
          />
          <AgentThinkingTurn />
        </>
      ) : null}
    </>
  )
}

type ReadOnlySessionNoticeProps = {
  tokenUsage: TokenUsage
  // True while the plan's location search runs, which blocks every session.
  isLocationSearchRunning: boolean
}

// Shown in place of the reply box when the open session cannot take replies. The
// session's cost stays visible below the notice, in the same place the reply box
// shows it, because it was spent whether or not the session still takes replies.
function ReadOnlySessionNotice({ tokenUsage, isLocationSearchRunning }: ReadOnlySessionNoticeProps) {
  return (
    <div>
      <div className="flex items-center gap-2 rounded-shape-md bg-surface-container-lowest/60 px-3 py-3 text-body-md text-outline">
        <MaterialIcon size="sm" name={isLocationSearchRunning ? "travel_explore" : "lock"} />
        <span>{isLocationSearchRunning ? "Searching for locations…" : "This session is read-only."}</span>
      </div>
      <div className="px-3 pt-2">
        <SessionCost tokenUsage={tokenUsage} />
      </div>
    </div>
  )
}

// A line above every plan session, shown even when the plan is on screen. The
// button opens the plan's page.
function GoToPlanBar({ planId, planName }: { planId: string; planName: string }) {
  return (
    <div className="flex shrink-0 items-center gap-2 border-b border-surface-container-high/60 bg-surface-container-lowest/60 px-4 py-2">
      <MaterialIcon size="sm" name="photo_camera" className="shrink-0 text-outline" />
      <TruncatedText text={planName} className="min-w-0 flex-1 text-body-md text-on-surface-variant" />
      <GoToPlanButton planId={planId} />
    </div>
  )
}

type PlanSessionViewProps = {
  sessionDetail: SessionDetail
  // The session's plan, passed apart from `sessionDetail` so it is never null here.
  plan: Plan
}

// The session area for a plan session: its turns, the schedule confirmation card,
// the location cards, and the reply box. Every button acts on the session's own
// plan, so the session works the same on every page.
function PlanSessionView({ sessionDetail, plan }: PlanSessionViewProps) {
  const { openSession } = useSessionPanel()
  const sameDayPlans = useSameDayPlans(plan)
  // The card the user pressed Approve on while the plan already has an approved
  // location. It waits here until the user confirms the replacement.
  const [locationPendingReplacement, setLocationPendingReplacement] = useState<{
    locationOptionId: string
    locationName: string
  } | null>(null)
  const shownSession = sessionDetail.session
  const sessionId = shownSession.session_id
  // The location search runs from the moment Scout Locations is pressed until
  // the first cards are stored, so the status line, the skeleton cards, and the
  // blocked reply box cover both the request and the polling that follows it.
  const isSearchingForLocations = openSession.scoutingPlanId === plan.plan_id || plan.location_search_in_progress
  const isReadOnly = isSessionReadOnly(plan, shownSession) || isSearchingForLocations
  // The location cards show in a session that holds a stored "location_options_intro"
  // message (the server adds one to the session the cards were built or revised
  // in), and in the session the location search is running in right now.
  const hasLocationIntro = sessionDetail.messages.some(
    (message) => message.message_kind === "location_options_intro",
  )
  const showLocationOptions =
    hasLocationIntro || openSession.locationSearchSessionId === sessionId
  const visibleTurns = visibleTurnsOf(sessionDetail.messages)
  const showLocationSearchStatus =
    isSearchingForLocations && sessionDetail.location_options.length === 0 && showLocationOptions
  const showScheduleConfirmation =
    planStepOf(plan) === "schedule_collected" && plan.shoot_schedule !== null && openSession.pendingUserReply === null
  const proposalCardContext: ProposalCardContext = {
    proposals: sessionDetail.shoot_schedule_proposals,
    currentSchedule: plan.shoot_schedule,
    isApproveDisabled: openSession.isSending || isReadOnly,
    approvingProposedShootScheduleId: openSession.approvingProposedShootScheduleId,
    onApprove: openSession.approveScheduleProposal,
  }
  const choiceCardContext: ChoiceCardContext = {
    isApplyDisabled: openSession.isSending || isReadOnly,
    proposals: proposalCardContext.proposals,
    approvingProposedShootScheduleId: openSession.approvingProposedShootScheduleId,
    onApprove: openSession.approveScheduleProposal,
    onSendReply: (replyText) => void openSession.sendReply(replyText),
  }
  // The button opens a new session of this plan and searches there with the
  // user's words. It is blocked while a reply is sending or a search runs.
  const newSessionScoutCardContext: NewSessionScoutCardContext = {
    isScoutDisabled: openSession.isSending || isReadOnly,
    onScoutInNewSession: (userRequest) => openSession.scoutLocations(plan.plan_id, userRequest),
  }
  // The cards sit right under the latest message that introduces them, so a
  // reply the user sends afterwards shows below the cards and not above them,
  // out of sight. While the first search runs there is no such message yet,
  // and the index is -1, which puts the cards at the end of the session.
  const locationOptionsTurnIndex = visibleTurns.findLastIndex(
    (visibleTurn) => visibleTurn.message.message_kind === "location_options_intro",
  )

  // Approving a card replaces the plan's approved location, from any session, and
  // the last approval wins. When there is already one, the user confirms first.
  function requestLocationApproval(locationOptionId: string) {
    const currentLocation = plan.location_approved_at ? plan.shoot_location : null
    if (currentLocation === null || currentLocation === undefined) {
      openSession.approveLocation(locationOptionId)
      return
    }
    const approvedCard = sessionDetail.location_options.find(
      (card) => card.location_option_id === locationOptionId,
    )
    setLocationPendingReplacement({
      locationOptionId,
      locationName: approvedCard?.location_option_name ?? "this place",
    })
  }

  function confirmLocationReplacement() {
    if (locationPendingReplacement !== null) {
      openSession.approveLocation(locationPendingReplacement.locationOptionId)
    }
    setLocationPendingReplacement(null)
  }

  const locationOptionsPanel = showLocationOptions ? (
    <LocationOptionsPanel
      locationOptions={sessionDetail.location_options}
      locationSearchInProgress={isSearchingForLocations}
      replacingLocationOptionId={openSession.replacingLocationOptionId}
      isBusy={openSession.isSending}
      isReadOnly={isReadOnly}
      isCompact
      onApprove={requestLocationApproval}
      onReject={openSession.rejectLocation}
      onRetry={openSession.retryLocations}
    />
  ) : null
  const lastVisibleTurn = visibleTurns.at(-1)
  const sessionScrollKey = [
    sessionId,
    lastVisibleTurn?.message.message_id ?? "none",
    visibleTurns.length,
    openSession.pendingUserReply?.text ?? "",
    sessionDetail.location_options.length,
    isSearchingForLocations ? "searching" : "idle",
    showScheduleConfirmation ? "confirm" : "session",
  ].join(":")

  return (
    <>
      <GoToPlanBar planId={plan.plan_id} planName={plan.plan_name} />
      <SessionScroller scrollKey={sessionScrollKey} stickToBottom={openSession.pendingUserReply !== null}>
        <div className="flex flex-col gap-5 px-4 pt-4 pb-6">
          <SessionTurnList
            visibleTurns={visibleTurns}
            pendingUserReply={openSession.pendingUserReply}
            proposalCardContext={proposalCardContext}
            choiceCardContext={choiceCardContext}
            newSessionScoutCardContext={newSessionScoutCardContext}
            confirmedPlanId={plan.plan_id}
            contentAfterTurnIndex={locationOptionsTurnIndex}
            contentAfterTurn={locationOptionsPanel}
          />
          {showScheduleConfirmation && plan.shoot_schedule !== null ? (
            <ShootScheduleConfirmationCard
              shootSchedule={plan.shoot_schedule}
              placeFormattedAddress={plan.place_formatted_address}
              sameDayPlans={sameDayPlans}
              isBusy={openSession.isSending || isReadOnly}
              onConfirm={openSession.confirmSchedule}
            />
          ) : null}
          {showLocationSearchStatus ? <AgentStatusTurn statusText="Gathering options for your location…" /> : null}
          {locationOptionsTurnIndex === -1 ? locationOptionsPanel : null}
        </div>
      </SessionScroller>
      <div className="flex shrink-0 flex-col gap-3 px-4 pb-4">
        {plan.failure_reason ? <PlanNextStepCallout plan={plan} /> : null}
        {isReadOnly ? (
          <ReadOnlySessionNotice
            tokenUsage={sessionDetail.token_usage}
            isLocationSearchRunning={isSearchingForLocations}
          />
        ) : (
          <ReplyComposer
            key={sessionId}
            sessionKey={sessionId}
            tokenUsage={sessionDetail.token_usage}
            isSending={openSession.isSending}
            replyErrorMessage={openSession.replyErrorMessage}
            onSend={openSession.sendReply}
          />
        )}
      </div>
      {locationPendingReplacement !== null && plan.shoot_location ? (
        <ReplaceLocationDialog
          currentLocationName={plan.shoot_location.location_name}
          newLocationName={locationPendingReplacement.locationName}
          onCancel={() => setLocationPendingReplacement(null)}
          onConfirm={confirmLocationReplacement}
        />
      ) : null}
    </>
  )
}

type SimpleSessionViewProps = {
  sessionKey: string
  visibleTurns: VisibleTurn[]
  tokenUsage: TokenUsage
  isReadOnly: boolean
  // The stored session's gear cards. Omitted for the New Plan draft, which has none.
  gearProposals?: GearProposal[]
}

// The session area for a session with no plan and for the New Plan draft: turns, the
// gear cards Claude showed, and the reply box, with no plan cards.
function SimpleSessionView({ sessionKey, visibleTurns, tokenUsage, isReadOnly, gearProposals }: SimpleSessionViewProps) {
  const { openSession } = useSessionPanel()
  const gearCardContext: GearCardContext | undefined =
    gearProposals === undefined
      ? undefined
      : {
          gearProposals,
          isActionDisabled: openSession.isSending || isReadOnly,
          pressingGearProposalId: openSession.pressingGearProposalId,
          onSave: openSession.saveGearProposal,
          onUnarchive: openSession.unarchiveGearProposal,
        }
  const sessionScrollKey = [sessionKey, visibleTurns.length, openSession.pendingUserReply?.text ?? ""].join(":")
  return (
    <>
      <SessionScroller scrollKey={sessionScrollKey} stickToBottom={openSession.pendingUserReply !== null}>
        <div className="flex flex-col gap-5 px-4 pt-4 pb-6">
          <SessionTurnList
            visibleTurns={visibleTurns}
            pendingUserReply={openSession.pendingUserReply}
            gearCardContext={gearCardContext}
          />
        </div>
      </SessionScroller>
      <div className="flex shrink-0 flex-col gap-3 px-4 pb-4">
        {isReadOnly ? (
          <ReadOnlySessionNotice tokenUsage={tokenUsage} isLocationSearchRunning={false} />
        ) : (
          <ReplyComposer
            key={sessionKey}
            sessionKey={sessionKey}
            tokenUsage={tokenUsage}
            isSending={openSession.isSending}
            replyErrorMessage={openSession.replyErrorMessage}
            onSend={openSession.sendReply}
          />
        )}
      </div>
    </>
  )
}

function PanelNotice({ children }: { children: ReactNode }) {
  return <div className="flex flex-1 items-center justify-center px-6 text-center text-body-md text-outline">{children}</div>
}

// The draft's opening line. Its time is fixed when the draft opens, so it does
// not change on every render.
function DraftSessionView() {
  const [openedAtIso] = useState(() => new Date().toISOString())
  const openingTurn: VisibleTurn = {
    message: unsavedMessage("assistant", DRAFT_OPENING_TEXT, openedAtIso),
    text: DRAFT_OPENING_TEXT,
  }
  return (
    <SimpleSessionView
      sessionKey="draft"
      visibleTurns={[openingTurn]}
      tokenUsage={EMPTY_TOKEN_USAGE}
      isReadOnly={false}
    />
  )
}

function renderOpenSession(openSession: OpenSession): ReactNode {
  if (openSession.kind === "draft") {
    return <DraftSessionView />
  }
  const { sessionDetail } = openSession
  if (sessionDetail.plan === null) {
    return (
      <SimpleSessionView
        sessionKey={sessionDetail.session.session_id}
        visibleTurns={visibleTurnsOf(sessionDetail.messages)}
        tokenUsage={sessionDetail.token_usage}
        isReadOnly={sessionDetail.session.is_archived}
        gearProposals={sessionDetail.gear_proposals}
      />
    )
  }
  return <PlanSessionView sessionDetail={sessionDetail} plan={sessionDetail.plan} />
}

// The last turn of the open session, as the live region needs it. The draft has
// no stored turns, so its opening line is never announced.
function lastTurnOf(openSession: OpenSession | null): LastSessionTurn | null {
  if (openSession === null || openSession.kind === "draft") {
    return null
  }
  const lastVisibleTurn = visibleTurnsOf(openSession.sessionDetail.messages).at(-1)
  if (lastVisibleTurn === undefined) {
    return null
  }
  return {
    messageId: lastVisibleTurn.message.message_id,
    messageRole: lastVisibleTurn.message.message_role,
    text: lastVisibleTurn.text,
  }
}

function sessionKeyOf(openSession: OpenSession | null): string | null {
  if (openSession === null) {
    return null
  }
  return openSession.kind === "draft" ? "draft" : openSession.sessionDetail.session.session_id
}

// The right side of the open panel: the open session, or a note while it loads,
// when it could not be opened, or when there is no session yet. A session that
// failed to open while another was showing leaves that session in place, with the
// error above it. A screen reader is told about each new assistant reply by
// `SessionReplyAnnouncer`, which stays on the page in every one of those states.
export function OpenSessionView() {
  const { openSession } = useSessionPanel()
  return (
    <>
      <SessionReplyAnnouncer
        sessionKey={sessionKeyOf(openSession.openSession)}
        lastTurn={lastTurnOf(openSession.openSession)}
        isReplyAwaited={openSession.pendingUserReply !== null}
      />
      <OpenSessionContent />
    </>
  )
}

function OpenSessionContent() {
  const { openSession } = useSessionPanel()
  if (openSession.openSession !== null) {
    return (
      <>
        {openSession.sessionLoadErrorMessage ? (
          <div className="shrink-0 px-4 pt-3">
            <ErrorMessage message={openSession.sessionLoadErrorMessage} />
          </div>
        ) : null}
        {renderOpenSession(openSession.openSession)}
      </>
    )
  }
  if (openSession.sessionLoadErrorMessage) {
    return (
      <div className="p-4">
        <ErrorMessage message={openSession.sessionLoadErrorMessage} />
      </div>
    )
  }
  if (openSession.isOpeningSession) {
    return <PanelNotice>Loading session…</PanelNotice>
  }
  return <PanelNotice>No session is open. Start a new session, or pick one from the list.</PanelNotice>
}
