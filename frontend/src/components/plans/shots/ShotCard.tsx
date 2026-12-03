import { useId, type MouseEvent, type ReactNode } from "react"
import { Link } from "react-router-dom"
import type { PinterestPin } from "../../../api/pinterestTypes.ts"
import type { PlanGear } from "../../../api/planGearTypes.ts"
import type { Shot, ShotCaptureStatus } from "../../../api/shotTypes.ts"
import { Button } from "../../Button.tsx"
import { Collapsible } from "../../Collapsible.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { HoverTooltip } from "../../HoverTooltip.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { PlanItemCard, SuggestionButtons } from "../PlanItemParts.tsx"
import { ShotCardDetails } from "./ShotCardDetails.tsx"
import { ShotCaptureStatusChip } from "./ShotCaptureStatusChip.tsx"
import { ShotImageBox } from "./ShotImageBox.tsx"
import type { ShotScheduleSummary } from "../../../schedule/shotScheduleSummary.ts"
import { formatShotNumber } from "../../../shots/shotListLayout.ts"
import { shotTypeIconNames, shotTypeLabels } from "./shotLabels.ts"

// The look shared by the icon buttons at the end of a card's second line. Only
// the hover color differs, so a destructive action can turn red.
const ACTION_BUTTON_CLASS_NAME =
  "inline-flex size-control-sm cursor-pointer items-center justify-center rounded-shape-sm text-outline transition-colors duration-short ease-standard"
const ACTION_BUTTON_HOVER_CLASS_NAME = "hover:bg-surface-container hover:text-on-surface"
const DESTRUCTIVE_ACTION_BUTTON_HOVER_CLASS_NAME = "hover:bg-error/15 hover:text-error"

// What a person can do with a shot card, handed over together so the card has
// one prop for them and not a dozen.
export type ShotCardActions = {
  onChangeCaptureStatus: (captureStatus: ShotCaptureStatus) => void
  // Each resolves to true when the change worked.
  onUploadImage: (imageFile: File) => Promise<boolean>
  onSetImageFromPin: (pin: PinterestPin) => Promise<boolean>
  onRemoveImage: () => Promise<boolean>
  // Open the card to show its details, or close it again.
  onToggleExpanded: () => void
  onEdit: () => void
  // Copy the shot to the place right below it.
  onDuplicate: () => void
  onAccept: () => void
  // Dismiss a suggestion, or remove an accepted shot.
  onRemove: () => void
}

// One icon button on the card: the tooltip text, the icon, and what pressing it
// does. A destructive action, such as Delete, turns red on hover.
type ShotActionButton = {
  label: string
  iconName: string
  isDestructive?: boolean
  onSelect: () => void
}

type ShotCardProps = {
  shot: Shot
  // The number of the shot on the list, counted from 1 through every setup, or
  // null for a suggestion, which has no place on the list yet.
  shotNumber: number | null
  // The kit items planned for the shot, in the order they were picked, or an
  // empty list when none is planned.
  plannedKitItems: PlanGear[]
  // True while the card is open and shows its description and kit items.
  // The Shots tab owns this, so it survives a drag into another setup.
  isExpanded: boolean
  actions: ShotCardActions
  // Where the shot sits on the Shoot Day schedule, read from the schedule. The
  // card only shows it. The time is changed on the Shoot Day tab.
  scheduleSummary: ShotScheduleSummary
  // The address of the Shoot Day tab with one block highlighted, so the
  // schedule chip can open the block's place on the chart.
  dayTabHref: (timelineEntryId: string) => string
  // The grip the card is dragged by, drawn at the start of the card, or null for
  // a card that is not dragged, such as a suggestion or the copy that follows the
  // pointer during a drag.
  dragHandle: ReactNode | null
}

// One shot as a card that is two lines of text while it is closed. From the left:
// the grip it is dragged by (accepted shots only), a small picture, and a text
// column with
//   1. "01 — Title" and the button that opens the card,
//   2. chips for its status on the shoot day, where it sits on the Shoot Day
//      schedule (a read-only link to the chart, shown only when it is scheduled),
//      and its framing, with
//      an icon button for each action (Edit shot, Duplicate shot, Remove
//      picture, Delete shot) at the end. Each button shows its action name in a
//      tooltip on hover.
// Pressing the card, or its open button, grows the whole description under the
// row, then the pose and lighting notes, followed by one chip for each planned
// kit item (`ShotCardDetails`). They
// are the only parts that are hidden, so a shot with no description and no kit
// items has nothing to open and shows no button.
// `Collapsible` animates the height with `motion`. Only the top row opens the
// card, so selecting the description text does not close it, and a press on the
// grip, the picture, the status chip, or an action button does what that control does
// and leaves the card as it is.
// A suggestion from Claude is a dashed amber card with Accept and Dismiss in the
// place of the action buttons, so it reads as "waiting for you" and is not mistaken for a
// shot that is already planned.
export function ShotCard({
  shot,
  shotNumber,
  plannedKitItems,
  isExpanded,
  actions,
  scheduleSummary,
  dayTabHref,
  dragHandle,
}: ShotCardProps) {
  const detailsId = useId()
  const hasDescription = shot.description !== null && shot.description !== ""
  const hasCreativeNotes = shot.pose !== null || shot.lighting !== null
  const hasPlannedKitItems = plannedKitItems.length > 0
  const hasDetails = hasDescription || hasCreativeNotes || hasPlannedKitItems
  const isSuggestion = shot.shot_status === "suggested"
  const isCaptured = shot.capture_status === "captured"
  const titleClassName = isCaptured
    ? "text-title-md font-semibold text-outline line-through"
    : "text-title-md font-semibold text-on-surface"

  // A press on the top row opens the card, unless it landed on a control. A
  // control is a button, a link, or an input, or the menu of the status chip.
  function toggleWhenPressIsNotOnControl(clickEvent: MouseEvent<HTMLDivElement>) {
    if (!hasDetails) {
      return
    }
    const pressedElement = clickEvent.target
    if (!(pressedElement instanceof Element)) {
      return
    }
    const pressIsOnControl = pressedElement.closest("button, a, input, [role='menu']") !== null
    if (pressIsOnControl) {
      return
    }
    actions.onToggleExpanded()
  }

  const actionButtons: ShotActionButton[] = [
    { label: "Edit shot", iconName: "edit", onSelect: actions.onEdit },
    { label: "Duplicate shot", iconName: "content_copy", onSelect: actions.onDuplicate },
  ]
  // The picture is too small to carry a remove button, so removing it is here.
  if (shot.reference_image_url !== null) {
    actionButtons.push({
      label: "Remove picture",
      iconName: "hide_image",
      onSelect: () => void actions.onRemoveImage(),
    })
  }
  actionButtons.push({
    label: "Delete shot",
    iconName: "delete",
    isDestructive: true,
    onSelect: actions.onRemove,
  })

  return (
    <PlanItemCard isSuggestion={isSuggestion} className="p-3">
      {/* The press on the row is a mouse shortcut. The button below it is what the keyboard and a screen reader use. */}
      {/* oxlint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions */}
      <div className={`flex items-center gap-3 ${hasDetails ? "cursor-pointer" : ""}`} onClick={toggleWhenPressIsNotOnControl}>
        {dragHandle}
        <ShotImageBox
          shot={shot}
          canEditImage={!isSuggestion}
          onUploadImage={actions.onUploadImage}
          onSetImageFromPin={actions.onSetImageFromPin}
        />
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <div className="flex min-w-0 items-center gap-2">
            {shotNumber === null ? null : (
              <span className="shrink-0 text-title-md font-semibold text-outline">
                {formatShotNumber(shotNumber)} —
              </span>
            )}
            <TruncatedText as="div" text={shot.title} className={`min-w-0 flex-1 ${titleClassName}`} />
            {hasDetails ? (
              <Button
                type="button"
                aria-expanded={isExpanded}
                aria-controls={detailsId}
                aria-label={`${isExpanded ? "Hide" : "Show"} the details of ${shot.title}`}
                className="inline-flex size-control-sm shrink-0 cursor-pointer items-center justify-center rounded-shape-sm text-outline transition-colors duration-short ease-standard hover:bg-surface-container hover:text-on-surface"
                onClick={actions.onToggleExpanded}
              >
                <MaterialIcon
                  size="md"
                  name="expand_more"
                  className={`transition-transform duration-medium ease-standard ${isExpanded ? "rotate-180" : ""}`}
                />
              </Button>
            ) : null}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {isSuggestion ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-primary-container/15 px-2 py-1 text-label-md text-primary">
                <MaterialIcon size="xs" name="auto_awesome" />
                Suggested
              </span>
            ) : (
              <ShotCaptureStatusChip
                shotTitle={shot.title}
                captureStatus={shot.capture_status}
                onChange={actions.onChangeCaptureStatus}
              />
            )}
            {scheduleSummary.summaryKind === "unscheduled" ? null : (
              <Link
                to={dayTabHref(scheduleSummary.timelineEntryId)}
                aria-label={
                  scheduleSummary.summaryKind === "own_block"
                    ? `Shown on the Timeline at ${scheduleSummary.timeRangeText}. Open it.`
                    : `Its setup is on the Timeline at ${scheduleSummary.timeRangeText}. Open it.`
                }
                className="inline-flex items-center gap-1 rounded-full bg-primary-container/15 px-2 py-1 text-label-md text-primary transition-colors duration-short ease-standard hover:bg-primary-container/25 focus-visible:outline-2 focus-visible:outline-primary"
              >
                <MaterialIcon size="xs" name="calendar_clock" />
                {scheduleSummary.summaryKind === "own_block"
                  ? scheduleSummary.timeRangeText
                  : `In setup block · ${scheduleSummary.timeRangeText}`}
              </Link>
            )}
            {shot.shot_type === null ? null : (
              <span className="inline-flex items-center gap-1 rounded-full bg-surface-container-high px-2 py-1 text-label-md text-on-surface-variant">
                <MaterialIcon size="xs" name={shotTypeIconNames[shot.shot_type]} />
                {shotTypeLabels[shot.shot_type]}
              </span>
            )}
            <div className="ml-auto flex shrink-0 items-center gap-2">
              {isSuggestion ? (
                <SuggestionButtons onAccept={actions.onAccept} onDismiss={actions.onRemove} />
              ) : (
                actionButtons.map((actionButton) => (
                  <HoverTooltip key={actionButton.label} label={actionButton.label}>
                    <Button
                      type="button"
                      aria-label={actionButton.label}
                      className={`${ACTION_BUTTON_CLASS_NAME} ${
                        actionButton.isDestructive === true
                          ? DESTRUCTIVE_ACTION_BUTTON_HOVER_CLASS_NAME
                          : ACTION_BUTTON_HOVER_CLASS_NAME
                      }`}
                      onClick={actionButton.onSelect}
                    >
                      <MaterialIcon size="md" name={actionButton.iconName} />
                    </Button>
                  </HoverTooltip>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
      {hasDetails ? (
        <Collapsible isOpen={isExpanded}>
          <ShotCardDetails
            detailsId={detailsId}
            description={shot.description}
            pose={shot.pose}
            lighting={shot.lighting}
            plannedKitItems={plannedKitItems}
          />
        </Collapsible>
      ) : null}
    </PlanItemCard>
  )
}
