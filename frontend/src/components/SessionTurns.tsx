import type { ReactNode } from "react"
import type {
  ChoiceOffer,
  GearProposal,
  GearProposalPointer,
  NewSessionScoutOffer,
  PlanMessage,
  ShootSchedule,
  ShootScheduleProposal,
  ShootScheduleProposalPointer,
} from "../api/types.ts"
import { AGENT_WORK_ICON_NAME } from "./agentWorkIcon.ts"
import { ChoiceMessage } from "./ChoiceMessage.tsx"
import { ApertureLoader } from "./ApertureLoader.tsx"
import { formatInstantClock } from "../dateFormat.ts"
import { CopyMessageButton } from "./CopyMessageButton.tsx"
import { GearProposalCard } from "./GearProposalCard.tsx"
import { MarkdownText } from "./MarkdownText.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { PersonAvatar } from "./profiles/PersonAvatar.tsx"
import { useSelectedPerson } from "../contexts/selectedPersonContext.ts"
import { ShootScheduleConfirmedMessage } from "./ShootScheduleConfirmedMessage.tsx"
import { ShootScheduleProposalCard } from "./ShootScheduleProposalCard.tsx"
import { Button } from "./Button.tsx"

function messageTimeLabel(createdAtIso: string): string {
  return formatInstantClock(new Date(createdAtIso))
}

// What a proposal card needs from the screen: the proposals of the open session,
// the schedule the plan has now, and the Approve button's state.
export type ProposalCardContext = {
  proposals: ShootScheduleProposal[]
  currentSchedule: ShootSchedule | null
  isApproveDisabled: boolean
  // The proposed schedule version whose Approve request is running, or null.
  approvingProposedShootScheduleId: string | null
  onApprove: (proposedShootScheduleId: string) => void
}

// What an option card needs from the screen: whether Apply is blocked, the
// proposals that schedule options point at, and what to do on Apply. A schedule
// option approves its proposal. A reply option sends its sentence.
export type ChoiceCardContext = {
  isApplyDisabled: boolean
  proposals: ShootScheduleProposal[]
  // The proposed schedule version whose Approve request is running, or null.
  approvingProposedShootScheduleId: string | null
  onApprove: (proposedShootScheduleId: string) => void
  onSendReply: (replyText: string) => void
}

// What the "Scout in a new session" button needs from the screen: whether it is
// blocked, and what to do when it is pressed. The search never starts on its
// own, so the user decides when the new session opens.
export type NewSessionScoutCardContext = {
  isScoutDisabled: boolean
  onScoutInNewSession: (userRequest: string) => void
}

// What a gear card needs from the screen: the cards of the open session, whether
// the buttons are blocked, which card's request is running, and what Save and
// Unarchive do.
export type GearCardContext = {
  gearProposals: GearProposal[]
  isActionDisabled: boolean
  // The card whose Save or Unarchive request is running, or null.
  pressingGearProposalId: string | null
  onSave: (gearProposalId: string, quantity: number) => void
  onUnarchive: (gearProposalId: string) => void
}

type SessionTurnProps = {
  message: PlanMessage
  text: string
  // Omit it where proposals cannot appear, such as a session with no plan. A
  // proposal turn then shows nothing.
  proposalCardContext?: ProposalCardContext
  // Omit it where option cards cannot appear. A choice turn then shows nothing.
  choiceCardContext?: ChoiceCardContext
  // Omit it where the button cannot appear. A new-session scout turn then shows nothing.
  newSessionScoutCardContext?: NewSessionScoutCardContext
  // Omit it where gear cards cannot appear, such as a plan's session. A gear turn
  // then shows nothing.
  gearCardContext?: GearCardContext
  // The plan a confirmed-schedule turn offers to open with a "Go to Plan"
  // button, shown even when that plan is on screen. Omit it in a session with no plan.
  confirmedPlanId?: string
}

type MessagePayload = NonNullable<PlanMessage["message_payload"]>

// A payload that points at a proposal has a `proposed_shoot_schedule_id`. A
// confirmed schedule payload does not.
function isProposalPointer(payload: MessagePayload): payload is ShootScheduleProposalPointer {
  return "proposed_shoot_schedule_id" in payload
}

// A payload that offers options has an `options` list.
function isChoiceOffer(payload: MessagePayload): payload is ChoiceOffer {
  return "options" in payload
}

// A payload that offers a search in a new session has the user's `user_request`.
function isNewSessionScoutOffer(payload: MessagePayload): payload is NewSessionScoutOffer {
  return "user_request" in payload
}

// A payload that points at gear cards has a `gear_proposal_ids` list.
function isGearProposalPointer(payload: MessagePayload): payload is GearProposalPointer {
  return "gear_proposal_ids" in payload
}

function proposedShootScheduleIdOf(message: PlanMessage): string | null {
  const payload = message.message_payload
  if (payload !== null && isProposalPointer(payload)) {
    return payload.proposed_shoot_schedule_id
  }
  return null
}

export function SessionTurn({
  message,
  text,
  proposalCardContext,
  choiceCardContext,
  newSessionScoutCardContext,
  gearCardContext,
  confirmedPlanId,
}: SessionTurnProps) {
  const timeLabel = messageTimeLabel(message.created_at)
  if (message.message_role === "user") {
    return (
      <UserTurn text={text} timeLabel={timeLabel} />
    )
  }

  if (message.message_kind === "shoot_schedule_proposal") {
    // The text of this turn is a sentence for Claude, so it is not shown or
    // copied. The card is drawn from the stored proposal. When the proposal is
    // not in the list, the turn shows nothing.
    const proposedShootScheduleId = proposedShootScheduleIdOf(message)
    if (proposalCardContext === undefined) {
      return null
    }
    const proposal = proposalCardContext.proposals.find(
      (storedProposal) => storedProposal.shoot_schedule_id === proposedShootScheduleId,
    )
    if (proposal === undefined) {
      return null
    }
    return (
      <AgentTurnFrame timeLabel={timeLabel}>
        <ShootScheduleProposalCard
          proposal={proposal}
          currentSchedule={proposalCardContext.currentSchedule}
          isApproveDisabled={proposalCardContext.isApproveDisabled}
          isApproving={proposalCardContext.approvingProposedShootScheduleId === proposal.shoot_schedule_id}
          onApprove={proposalCardContext.onApprove}
        />
      </AgentTurnFrame>
    )
  }

  if (message.message_kind === "choice_options") {
    // The turn's text lists the options for Claude. The card is drawn from the
    // payload. Without the payload or the context, the turn shows nothing.
    const choiceOffer = message.message_payload
    if (choiceCardContext === undefined || choiceOffer === null || !isChoiceOffer(choiceOffer)) {
      return null
    }
    return (
      <AgentTurnFrame timeLabel={timeLabel}>
        <ChoiceOfferCard choiceOffer={choiceOffer} choiceCardContext={choiceCardContext} />
      </AgentTurnFrame>
    )
  }

  if (message.message_kind === "new_session_scout_offer") {
    // The turn's text tells Claude a button was shown. The button is drawn
    // from the payload. Without the payload or the context, the turn shows nothing.
    const newSessionScoutOffer = message.message_payload
    if (
      newSessionScoutCardContext === undefined ||
      newSessionScoutOffer === null ||
      !isNewSessionScoutOffer(newSessionScoutOffer)
    ) {
      return null
    }
    return (
      <AgentTurnFrame timeLabel={timeLabel}>
        <NewSessionScoutCard
          newSessionScoutOffer={newSessionScoutOffer}
          newSessionScoutCardContext={newSessionScoutCardContext}
        />
      </AgentTurnFrame>
    )
  }

  if (message.message_kind === "gear_proposals") {
    // The turn's text lists the cards for Claude. Each card is drawn from its
    // stored row, in the order the payload names them. A card missing from the
    // list is skipped, and with no context the turn shows nothing.
    const gearProposalPointer = message.message_payload
    if (
      gearCardContext === undefined ||
      gearProposalPointer === null ||
      !isGearProposalPointer(gearProposalPointer)
    ) {
      return null
    }
    const gearProposalsOfTurn: GearProposal[] = []
    for (const gearProposalId of gearProposalPointer.gear_proposal_ids) {
      const storedGearProposal = gearCardContext.gearProposals.find(
        (gearProposal) => gearProposal.gear_proposal_id === gearProposalId,
      )
      if (storedGearProposal !== undefined) {
        gearProposalsOfTurn.push(storedGearProposal)
      }
    }
    if (gearProposalsOfTurn.length === 0) {
      return null
    }
    return (
      <AgentTurnFrame timeLabel={timeLabel}>
        <div className="flex flex-col gap-3">
          {gearProposalsOfTurn.map((gearProposal) => (
            <GearProposalCard
              key={gearProposal.gear_proposal_id}
              gearProposal={gearProposal}
              isActionDisabled={gearCardContext.isActionDisabled}
              isPressing={gearCardContext.pressingGearProposalId === gearProposal.gear_proposal_id}
              onSave={gearCardContext.onSave}
              onUnarchive={gearCardContext.onUnarchive}
            />
          ))}
        </div>
      </AgentTurnFrame>
    )
  }

  return (
    <AgentTurnFrame timeLabel={timeLabel} copyText={text}>
      <AgentTurnBody message={message} text={text} confirmedPlanId={confirmedPlanId} />
    </AgentTurnFrame>
  )
}

type ChoiceOfferCardProps = {
  choiceOffer: ChoiceOffer
  choiceCardContext: ChoiceCardContext
}

// The options of one choice turn. A schedule option is already stored as a
// proposed schedule version, so Apply approves it and the card locks once one
// is approved. A reply option sends its sentence.
function ChoiceOfferCard({ choiceOffer, choiceCardContext }: ChoiceOfferCardProps) {
  const shootScheduleStatusOf = (proposedShootScheduleId: string | null) =>
    choiceCardContext.proposals.find((proposal) => proposal.shoot_schedule_id === proposedShootScheduleId)
      ?.shoot_schedule_status
  const appliedOptionIndex = choiceOffer.options.findIndex(
    (option) =>
      option.proposed_shoot_schedule_id !== null &&
      shootScheduleStatusOf(option.proposed_shoot_schedule_id) === "confirmed",
  )
  const applyingOptionIndex = choiceOffer.options.findIndex(
    (option) =>
      option.proposed_shoot_schedule_id !== null &&
      option.proposed_shoot_schedule_id === choiceCardContext.approvingProposedShootScheduleId,
  )
  const hasAppliedOption = appliedOptionIndex >= 0

  function applyOption(optionId: string) {
    const option = choiceOffer.options[Number(optionId)]
    if (option.proposed_shoot_schedule_id !== null) {
      choiceCardContext.onApprove(option.proposed_shoot_schedule_id)
    } else if (option.reply_text !== null) {
      choiceCardContext.onSendReply(option.reply_text)
    }
  }

  return (
    <ChoiceMessage
      options={choiceOffer.options.map((option, optionIndex) => ({
        optionId: String(optionIndex),
        chipLabel: option.chip_label,
        content: option.content,
      }))}
      optionsTitle={choiceOffer.title ?? undefined}
      optionsHint="Pick one to apply"
      isApplyDisabled={choiceCardContext.isApplyDisabled || hasAppliedOption}
      applyingOptionId={applyingOptionIndex >= 0 ? String(applyingOptionIndex) : null}
      appliedOptionId={hasAppliedOption ? String(appliedOptionIndex) : null}
      onApply={applyOption}
    />
  )
}

type NewSessionScoutCardProps = {
  newSessionScoutOffer: NewSessionScoutOffer
  newSessionScoutCardContext: NewSessionScoutCardContext
}

// The user's request and the button that opens a new session to search for it.
// This session already holds a set of location cards, and a session holds one set.
function NewSessionScoutCard({ newSessionScoutOffer, newSessionScoutCardContext }: NewSessionScoutCardProps) {
  return (
    <div className="flex flex-col gap-3">
      <p className="text-body-lg leading-relaxed">
        Look for: <span className="font-medium">“{newSessionScoutOffer.user_request}”</span>
      </p>
      <Button
        type="button"
        disabled={newSessionScoutCardContext.isScoutDisabled}
        className="flex cursor-pointer items-center gap-2 self-start rounded-shape-sm bg-surface-container-high px-4 h-control-md text-label-lg text-on-surface shadow-raised transition-colors hover:bg-surface-bright disabled:cursor-not-allowed disabled:opacity-50"
        onClick={() => newSessionScoutCardContext.onScoutInNewSession(newSessionScoutOffer.user_request)}
      >
        <MaterialIcon size="md" name={AGENT_WORK_ICON_NAME} className="text-primary" />
        <span>Scout in a new session</span>
      </Button>
    </div>
  )
}

// A turn the user typed: their avatar and the time above a right-aligned
// bubble. The avatar is the same `PersonAvatar` the sidebar shows.
function UserTurn({ text, timeLabel }: { text: string; timeLabel: string }) {
  const person = useSelectedPerson()
  return (
    <div className="group flex flex-col items-end gap-4 pl-4 page-medium:pl-8">
      <div className="flex items-center gap-2">
        <div className="flex items-center gap-2">
          <span className="text-label-md text-outline">{timeLabel}</span>
          <span className="text-label-lg font-semibold text-on-surface">You</span>
        </div>
        <PersonAvatar person={person} />
      </div>
      <div className="mr-6 max-w-2xl rounded-shape-lg rounded-tr-shape-xs bg-surface-container-high px-4 py-4 text-on-surface shadow-raised">
        <p className="text-body-lg leading-relaxed whitespace-pre-wrap">{text}</p>
      </div>
      <div className="-mt-2 mr-6">
        <CopyMessageButton text={text} />
      </div>
    </div>
  )
}

// Chooses the layout for an assistant turn from its stored kind. A
// confirmation turn without its saved schedule falls back to its text.
function AgentTurnBody({
  message,
  text,
  confirmedPlanId,
}: {
  message: PlanMessage
  text: string
  confirmedPlanId: string | undefined
}) {
  const messageKind = message.message_kind
  switch (messageKind) {
    case "shoot_schedule_confirmed":
      if (
        message.message_payload !== null &&
        !isProposalPointer(message.message_payload) &&
        !isChoiceOffer(message.message_payload) &&
        !isNewSessionScoutOffer(message.message_payload) &&
        !isGearProposalPointer(message.message_payload)
      ) {
        return <ShootScheduleConfirmedMessage shootSchedule={message.message_payload} planIdToOpen={confirmedPlanId} />
      }
      return <MarkdownText text={text} />
    case "text":
    case "location_options_intro":
      // The agent writes these turns in markdown, so they are drawn as formatted text.
      return <MarkdownText text={text} />
    case "shoot_schedule_proposal":
    case "choice_options":
    case "new_session_scout_offer":
    case "gear_proposals":
      // Drawn as a card by `SessionTurn`, never as text.
      return null
    default: {
      const unexpectedMessageKind: never = messageKind
      return unexpectedMessageKind
    }
  }
}

type AgentTurnFrameProps = {
  timeLabel: string | null
  // Text the copy button puts on the clipboard. Omit it for turns with
  // nothing to copy, such as the thinking and status turns.
  copyText?: string
  children: ReactNode
}

// The header and bubble of an assistant turn. The header shows the avatar of
// the personality the person picked and the agent name they chose on the
// Agent settings page, read from the selected person, so a new choice shows
// in every session at once. The avatar is a circle the size of the user's
// `PersonAvatar`, so both sides of the session look alike.
function AgentTurnFrame({ timeLabel, copyText, children }: AgentTurnFrameProps) {
  const person = useSelectedPerson()
  return (
    <div className="group flex flex-col gap-4 pr-4 page-medium:pr-8">
      <div className="flex items-center gap-2">
        <span
          aria-hidden="true"
          className="flex h-8 w-8 shrink-0 overflow-hidden rounded-full border border-surface-container-high bg-surface-container-high"
        >
          <img alt="" className="h-full w-full object-cover" src={person.agent_archetype_avatar_path} />
        </span>
        <div className="flex items-center gap-2">
          <span className="text-label-lg font-semibold text-on-surface">{person.agent_name}</span>
          {timeLabel ? <span className="text-label-md text-outline">{timeLabel}</span> : null}
        </div>
      </div>
      <div className="ml-10">
        <div className="rounded-shape-lg rounded-tl-shape-xs bg-surface-container-low px-4 py-5 text-on-surface shadow-raised">
          {children}
        </div>
        {copyText ? (
          <div className="mt-1">
            <CopyMessageButton text={copyText} />
          </div>
        ) : null}
      </div>
    </div>
  )
}

export function AgentThinkingTurn() {
  const person = useSelectedPerson()
  return (
    <div role="status" aria-live="polite" aria-label={`${person.agent_name} is thinking`}>
      <AgentTurnFrame timeLabel={null}>
        <ApertureLoader sizePixels={36} />
      </AgentTurnFrame>
    </div>
  )
}

// An assistant turn that tells the user what the agent is doing right now,
// for work that takes a while and has no stored message yet, such as the
// location search that starts when the user confirms the shoot schedule.
export function AgentStatusTurn({ statusText }: { statusText: string }) {
  return (
    <div role="status" aria-live="polite">
      <AgentTurnFrame timeLabel={null}>
        <div className="flex items-center gap-3">
          <ApertureLoader sizePixels={24} />
          <p className="text-body-lg leading-relaxed text-on-surface-variant">{statusText}</p>
        </div>
      </AgentTurnFrame>
    </div>
  )
}
