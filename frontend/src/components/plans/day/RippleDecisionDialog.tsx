import type { PendingRippleDecision, RippleDecision } from "../../../hooks/useTimelineChange.ts"
import { formatDurationMinutes } from "../../../schedule/scheduleMinutes.ts"
import { PRIMARY_BUTTON_CLASS_NAME, SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { ConfirmDialog } from "../../ConfirmDialog.tsx"

type RippleDecisionDialogProps = {
  pendingDecision: PendingRippleDecision
  onAnswer: (decision: RippleDecision) => void
}

// How many names the dialog lists before it says "and N more".
const LISTED_NAME_LIMIT = 5

function describeShift(rippleMinutes: number): string {
  const direction = rippleMinutes > 0 ? "later" : "earlier"
  return `${formatDurationMinutes(Math.abs(rippleMinutes))} ${direction}`
}

function ListedNames({ names }: { names: string[] }) {
  const shownNames = names.slice(0, LISTED_NAME_LIMIT)
  const hiddenCount = names.length - shownNames.length
  return (
    <ul className="mt-2 flex flex-col gap-1 text-body-md text-on-surface">
      {shownNames.map((name, nameIndex) => (
        <li key={`${name}-${nameIndex}`} className="list-inside list-disc">
          {name}
        </li>
      ))}
      {hiddenCount > 0 ? <li className="list-inside list-disc">and {hiddenCount} more</li> : null}
    </ul>
  )
}

// The question the Shoot Day asks when the plan's "Ripple shots" setting is off
// and a move or resize would shift later shots, and the explanation when it
// cannot shift them at all. Nothing has been saved while it is open. "Keep their
// times" is the main button, because leaving the later shots alone is the safe
// answer, and "Shift later shots" is the quieter one. Cancel drops the edit.
// When something is in the way (a locked block, an activity, or the end of the
// schedule), the only choices are to keep the times or cancel, and the dialog
// says what is in the way.
export function RippleDecisionDialog({ pendingDecision, onAnswer }: RippleDecisionDialogProps) {
  const { changePlan, editedBlockName, laterBlockNames } = pendingDecision
  const isBlocked = changePlan.blockedReasons.length > 0
  const laterBlockCount = laterBlockNames.length

  if (isBlocked) {
    return (
      <ConfirmDialog
        iconName="block"
        iconWellClassName="bg-error/15 text-error"
        heading="Later shots can't shift"
        body={
          <>
            <p>
              Moving {editedBlockName} would push {laterBlockCount === 1 ? "1 later shot" : `${laterBlockCount} later shots`}{" "}
              {describeShift(changePlan.rippleMinutes)}, but something is in the way:
            </p>
            <ul className="mt-2 flex flex-col gap-1 text-body-md text-on-surface">
              {changePlan.blockedReasons.map((blockedReason) => (
                <li key={blockedReason} className="list-inside list-disc">
                  {blockedReason}
                </li>
              ))}
            </ul>
            <p className="mt-2">The later shots will keep their times.</p>
          </>
        }
        confirmLabel="Keep their times"
        confirmClassName={PRIMARY_BUTTON_CLASS_NAME}
        shouldConfirmOnCommandEnter
        onCancel={() => onAnswer("cancel")}
        onConfirm={() => onAnswer("keep_their_times")}
      />
    )
  }

  return (
    <ConfirmDialog
      iconName="move_down"
      iconWellClassName="bg-primary-container/15 text-primary"
      heading="Shift later shots?"
      body={
        <>
          <p>
            This change moves the end of {editedBlockName}. {laterBlockCount === 1 ? "1 later shot" : `${laterBlockCount} later shots`} in
            the same row can shift {describeShift(changePlan.rippleMinutes)} to keep their spacing:
          </p>
          <ListedNames names={laterBlockNames} />
        </>
      }
      confirmLabel="Keep their times"
      confirmClassName={PRIMARY_BUTTON_CLASS_NAME}
      shouldConfirmOnCommandEnter
      secondaryLabel="Shift later shots"
      secondaryClassName={SECONDARY_BUTTON_CLASS_NAME}
      onCancel={() => onAnswer("cancel")}
      onSecondary={() => onAnswer("shift_later_shots")}
      onConfirm={() => onAnswer("keep_their_times")}
    />
  )
}
