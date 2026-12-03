import { describeScheduleChanges } from "../api/shootScheduleChanges.ts"
import { formatLocation, shootDateLabelOf } from "../api/shootScheduleLabel.ts"
import type { ShootSchedule, ShootScheduleProposal } from "../api/types.ts"
import { shootWindowMinuteRange } from "../schedule/scheduleMinutes.ts"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { FactChip, ShootWindowStrip } from "./ShootScheduleConfirmationCard.tsx"
import { Button } from "./Button.tsx"

// The session turn stored when Claude proposes a change to the shoot schedule. It
// draws the complete schedule that would be saved. Nothing changes on the plan
// until the user presses Approve. A card whose version is still "proposed" also
// lists what differs from the plan's current schedule, and a "confirmed" card
// shows that it was approved instead of the button.

type ShootScheduleProposalCardProps = {
  proposal: ShootScheduleProposal
  // The schedule the plan has now, or null when the plan has none.
  currentSchedule: ShootSchedule | null
  // True while any request is in flight or the plan's location search runs.
  isApproveDisabled: boolean
  // True while the request that approves this proposal runs.
  isApproving: boolean
  onApprove: (proposedShootScheduleId: string) => void
}

type ProposalStatusBadgeProps = {
  shootScheduleStatus: ShootScheduleProposal["shoot_schedule_status"]
}

function ProposalStatusBadge({ shootScheduleStatus }: ProposalStatusBadgeProps) {
  if (shootScheduleStatus === "confirmed") {
    return (
      <span className="inline-flex items-center gap-1 rounded-shape-xs bg-primary-container/15 px-2 py-1 text-label-md font-semibold tracking-wider text-primary uppercase">
        <MaterialIcon size="xs" name="check_circle" />
        Approved
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-shape-xs bg-surface-container-high px-2 py-1 text-label-md font-semibold tracking-wider text-on-surface-variant uppercase">
      <MaterialIcon size="xs" name="pending" />
      Waiting for approval
    </span>
  )
}

export function ShootScheduleProposalCard({
  proposal,
  currentSchedule,
  isApproveDisabled,
  isApproving,
  onApprove,
}: ShootScheduleProposalCardProps) {
  const proposedSchedule = proposal.shoot_schedule
  const shootWindow = shootWindowMinuteRange(proposedSchedule)
  const shootDateLabel = shootDateLabelOf(proposedSchedule)
  const isPending = proposal.shoot_schedule_status === "proposed"
  const scheduleChanges =
    isPending && currentSchedule !== null ? describeScheduleChanges(currentSchedule, proposedSchedule) : []

  return (
    <div className="@container flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-label-lg font-semibold text-primary">
          <MaterialIcon size="md" name="edit_calendar" />
          <span>Proposed shoot schedule</span>
        </div>
        <ProposalStatusBadge shootScheduleStatus={proposal.shoot_schedule_status} />
      </div>
      {shootWindow !== null ? <ShootWindowStrip shootWindow={shootWindow} /> : null}
      <div className="grid grid-cols-1 gap-3 @lg:grid-cols-3">
        <FactChip iconName="photo_camera" label="Subject" value={proposedSchedule.subject} />
        <FactChip iconName="location_on" label="Location" value={formatLocation(proposedSchedule)} />
        <FactChip iconName="calendar_today" label="Date" value={shootDateLabel} />
      </div>
      {scheduleChanges.length > 0 ? (
        <div className="rounded-shape-md border border-primary/20 bg-primary-container/10 p-4">
          <span className="block text-label-md tracking-wider text-primary uppercase">Changed from your current schedule</span>
          <ul className="mt-2 flex flex-col gap-2">
            {scheduleChanges.map((scheduleChange) => (
              <li key={scheduleChange.label} className="flex flex-wrap items-center gap-x-2 text-body-md text-on-surface">
                <span className="font-semibold">{scheduleChange.label}</span>
                <span className="text-outline line-through">{scheduleChange.before}</span>
                <MaterialIcon size="xs" name="arrow_forward" className="text-primary" />
                <span>{scheduleChange.after}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {isPending ? (
        <div className="flex justify-end">
          <Button
            type="button"
            disabled={isApproveDisabled}
            onClick={() => onApprove(proposal.shoot_schedule_id)}
            className="inline-flex shrink-0 cursor-pointer items-center gap-2 rounded-shape-md bg-primary-container px-5 h-control-md text-label-lg font-semibold text-on-primary-container shadow-glow-sm transition-all hover:bg-secondary active:scale-95 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <MaterialIcon size="md" name="check_circle" />
            <span>{isApproving ? "Approving…" : "Approve"}</span>
          </Button>
        </div>
      ) : null}
    </div>
  )
}
